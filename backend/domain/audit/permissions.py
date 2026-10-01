from rest_framework.permissions import IsAuthenticated


class AuditReadPermission(IsAuthenticated):
    """Restaurant-level OWNER/MANAGER policy is applied by the scoped selector."""
