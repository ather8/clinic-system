from rest_framework import serializers
from .models import Patient


class PatientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Patient
        fields = '__all__'

class MyPatientSerializer(PatientSerializer):
    """What a patient may change on their own record."""

    class Meta(PatientSerializer.Meta):
        read_only_fields = ('user',)
