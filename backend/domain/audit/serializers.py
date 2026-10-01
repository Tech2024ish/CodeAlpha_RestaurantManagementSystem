from rest_framework import serializers

from .models import AuditEvent


class AuditEventSerializer(serializers.ModelSerializer):
    actor_id = serializers.IntegerField(read_only=True)
    actor_email = serializers.EmailField(source="actor.email", read_only=True)
    actor_first_name = serializers.CharField(source="actor.first_name", read_only=True)
    actor_last_name = serializers.CharField(source="actor.last_name", read_only=True)

    class Meta:
        model = AuditEvent
        fields = (
            "id",
            "actor_id",
            "actor_email",
            "actor_first_name",
            "actor_last_name",
            "action",
            "resource_type",
            "resource_id",
            "created_at",
            "metadata",
        )
        read_only_fields = fields
