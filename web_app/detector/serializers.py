"""DRF-сериализаторы для REST API (используются Desktop-клиентом)."""
from rest_framework import serializers

from . import services
from .models import ActionLog, ComparisonResult, Document, ExperimentResult


class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = ["id", "title", "content", "created_at", "shingle_size",
                  "simhash_value", "minhash_signature"]


class DocumentUploadSerializer(serializers.Serializer):
    """Загрузка документа: текст вручную или .txt/.md файл."""
    title = serializers.CharField(max_length=255)
    content = serializers.CharField(required=False, allow_blank=True)
    file = serializers.FileField(required=False)
    k = serializers.IntegerField(required=False, min_value=1)
    by_chars = serializers.BooleanField(required=False)

    def validate(self, data):
        file = data.get("file")
        if file:
            name = file.name.lower()
            if not name.endswith((".txt", ".md")):
                raise serializers.ValidationError(
                    "Поддерживаются только файлы .txt и .md")
            try:
                data["content"] = file.read().decode("utf-8")
            except UnicodeDecodeError:
                raise serializers.ValidationError(
                    "Файл должен быть в кодировке UTF-8")
        elif not data.get("content"):
            raise serializers.ValidationError(
                "Нужен либо текст content, либо файл file")
        return data


class CompareSerializer(serializers.Serializer):
    """Парное сравнение: два текста или два id документов."""
    source_text = serializers.CharField(required=False, allow_blank=True)
    target_text = serializers.CharField(required=False, allow_blank=True)
    source_doc_id = serializers.IntegerField(required=False)
    target_doc_id = serializers.IntegerField(required=False)
    k = serializers.IntegerField(required=False, min_value=1)
    by_chars = serializers.BooleanField(required=False)
    num_perm = serializers.IntegerField(required=False, min_value=2)
    rk_window = serializers.IntegerField(required=False, min_value=2)
    save = serializers.BooleanField(default=False)


class SearchSerializer(serializers.Serializer):
    text = serializers.CharField()
    k = serializers.IntegerField(required=False, min_value=1)
    by_chars = serializers.BooleanField(required=False)
    num_perm = serializers.IntegerField(required=False, min_value=2)
    bands = serializers.IntegerField(required=False, min_value=1)
    rows = serializers.IntegerField(required=False, min_value=1)

    def validate(self, data):
        params = services.get_params(data)
        if params["bands"] * params["rows"] != params["num_perm"]:
            raise serializers.ValidationError(
                "Требуется M = b * r: получено "
                f"M={params['num_perm']}, b={params['bands']}, r={params['rows']}. "
                "Например, M=128, b=16, r=8.")
        return data


class BenchmarkSerializer(serializers.Serializer):
    text = serializers.CharField()
    k = serializers.IntegerField(required=False, min_value=1)
    num_perm = serializers.IntegerField(required=False, min_value=2)
    bands = serializers.IntegerField(required=False, min_value=1)
    rows = serializers.IntegerField(required=False, min_value=1)
    seed = serializers.IntegerField(required=False)

    def validate(self, data):
        params = services.get_params(data)
        if params["bands"] * params["rows"] != params["num_perm"]:
            raise serializers.ValidationError(
                "Требуется M = b * r: получено "
                f"M={params['num_perm']}, b={params['bands']}, r={params['rows']}. "
                "Например, M=128, b=16, r=8.")
        return data


class ComparisonResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = ComparisonResult
        fields = "__all__"


class ExperimentResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExperimentResult
        fields = "__all__"


class ActionLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = ActionLog
        fields = ["id", "action", "message", "created_at"]
