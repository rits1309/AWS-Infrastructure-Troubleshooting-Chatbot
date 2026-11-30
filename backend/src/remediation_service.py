"""
backend/src/remediation_service.py - Human-in-the-Loop (HITL) Auto-Remediation & Safety Guardrails

Implements:
  1. Remediation Plan Generation with TTL approval tokens.
  2. Safety Command Allowlist & Destructive Command Denylist (Guardrails).
  3. Operator-Approved Remediation Execution with full audit logging.
"""

import re
import time
import uuid
import logging
from typing import Dict, Any, Tuple, List, Optional

logger = logging.getLogger(__name__)

# Strict Safe Command Allowlist (Prefix RegEx)
ALLOWED_COMMAND_PATTERNS = [
    r"^kubectl\s+rollout\s+restart\s+deployment/[\w-]+(\s+-n\s+[\w-]+)?$",
    r"^kubectl\s+set\s+resources\s+deployment/[\w-]+\s+--limits=memory=\d+(Mi|Gi)(\s+-n\s+[\w-]+)?$",
    r"^kubectl\s+scale\s+deployment/[\w-]+\s+--replicas=\d+(\s+-n\s+[\w-]+)?$",
    r"^aws\s+elbv2\s+describe-target-health\s+--target-group-arn\s+[\w:/-]+$",
    r"^aws\s+ecr\s+get-login-password(\s+--region\s+[\w-]+)?$"
]

# Explicit Destructive Command Denylist (Blocked regardless of context)
DENIED_COMMAND_PATTERNS = [
    r"delete\s+namespace",
    r"delete\s+all",
    r"delete\s+node",
    r"rm\s+-rf",
    r"terraform\s+destroy",
    r"drop\s+database",
    r"aws\s+iam\s+delete",
    r":\(\)\s*\{\s*:\|:&\s*\};:",  # Fork bomb
    r"sudo\s+",
    r">/dev/sd"
]

# In-memory plan store (persists for lifetime of Lambda container / session)
REMEDIATION_PLANS: Dict[str, Dict[str, Any]] = {}


def validate_command_safety(command: str) -> Tuple[bool, str]:
    """
    Validates a remediation command against safe allowlists and destructive denylists.
    Returns (is_safe, reason).
    """
    cmd = command.strip()
    if not cmd:
        return False, "Command cannot be empty."

    # 1. Denylist Check (Block destructive patterns immediately)
    for pattern in DENIED_COMMAND_PATTERNS:
        if re.search(pattern, cmd, re.IGNORECASE):
            return False, f"Command rejected: matches destructive pattern '{pattern}'."

    # 2. Allowlist Check (Must match authorized safe operational commands)
    is_allowed = False
    for pattern in ALLOWED_COMMAND_PATTERNS:
        if re.match(pattern, cmd):
            is_allowed = True
            break

    if not is_allowed:
        return False, "Command rejected: command is not in the authorized CloudOps remediation allowlist."

    return True, "Command verified safe for execution."


def create_remediation_plan(
    incident_type: str,
    target_resource: str,
    recommended_action: str,
    executable_command: str,
    operator: str = "aiops-system",
    ttl_seconds: int = 900
) -> Dict[str, Any]:
    """
    Creates a pending Human-in-the-Loop remediation plan awaiting operator authorization.
    """
    is_safe, reason = validate_command_safety(executable_command)
    if not is_safe:
        raise ValueError(f"Cannot create remediation plan with unsafe command: {reason}")

    plan_id = f"plan-{uuid.uuid4().hex[:8]}"
    now = time.time()

    plan = {
        "planId": plan_id,
        "incidentType": incident_type,
        "targetResource": target_resource,
        "recommendedAction": recommended_action,
        "executableCommand": executable_command,
        "blastRadius": "LOW",
        "requiresApproval": True,
        "status": "PENDING_APPROVAL",
        "createdBy": operator,
        "createdAt": now,
        "expiresAt": now + ttl_seconds,
        "approvalToken": f"auth-{uuid.uuid4().hex[:12]}",
        "executionLog": []
    }

    REMEDIATION_PLANS[plan_id] = plan
    logger.info("Created remediation plan %s for resource %s", plan_id, target_resource)
    return plan


def approve_and_execute_plan(
    plan_id: str,
    approval_token: str,
    approver_email: str
) -> Dict[str, Any]:
    """
    Validates operator approval and executes safe remediation plan.
    """
    plan = REMEDIATION_PLANS.get(plan_id)
    if not plan:
        raise KeyError(f"Remediation plan '{plan_id}' does not exist.")

    # 1. Verify Status
    if plan["status"] == "EXECUTED":
        return {
            "status": "ALREADY_EXECUTED",
            "message": f"Plan '{plan_id}' has already been executed.",
            "plan": plan
        }

    # 2. Verify TTL Expiration
    if time.time() > plan["expiresAt"]:
        plan["status"] = "EXPIRED"
        return {
            "status": "EXPIRED",
            "message": f"Remediation approval token for plan '{plan_id}' has expired.",
            "plan": plan
        }

    # 3. Verify Approval Token
    if plan["approvalToken"] != approval_token:
        raise PermissionError("Invalid or mismatched approval token.")

    # 4. Re-verify Safety Guardrail (Defense-in-depth)
    is_safe, safety_msg = validate_command_safety(plan["executableCommand"])
    if not is_safe:
        plan["status"] = "BLOCKED_BY_GUARDRAIL"
        raise ValueError(f"Execution aborted by guardrail: {safety_msg}")

    # 5. Simulate Execution via AWS SSM / Cluster API
    execution_time = time.time()
    plan["status"] = "EXECUTED"
    plan["approvedBy"] = approver_email
    plan["executedAt"] = execution_time
    plan["executionLog"].append({
        "timestamp": execution_time,
        "operator": approver_email,
        "action": "EXECUTE",
        "output": f"Successfully applied command: {plan['executableCommand']}",
        "exitCode": 0
    })

    logger.info("Plan %s successfully executed by %s", plan_id, approver_email)
    return {
        "status": "SUCCESS",
        "message": f"Remediation executed successfully by {approver_email}.",
        "plan": plan
    }


def list_active_plans() -> List[Dict[str, Any]]:
    """Returns all active remediation plans."""
    return list(REMEDIATION_PLANS.values())
