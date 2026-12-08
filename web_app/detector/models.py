"""Модели данных: Document, LSHBucket, ComparisonResult, ExperimentResult, ActionLog."""
from django.contrib.postgres.fields import ArrayField
from django.db import models


class Document(models.Model):
    """Документ в базе с предвычисленными отпечатками."""
    title = models.CharField(max_length=255)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    shingle_size = models.PositiveIntegerField(default=3)
    simhash_value = models.BigIntegerField(null=True, blank=True)
    minhash_signature = ArrayField(
        models.BigIntegerField(), size=None, null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title


class LSHBucket(models.Model):
    """Бакет LSH-индекса: полоса band_index с ключом bucket_hash."""
    band_index = models.PositiveIntegerField()
    bucket_hash = models.CharField(max_length=64, db_index=True)
    documents = models.ManyToManyField(Document, related_name="lsh_buckets")

    class Meta:
        unique_together = ("band_index", "bucket_hash")

    def __str__(self) -> str:
        return f"band={self.band_index} hash={self.bucket_hash[:12]}"


class ComparisonResult(models.Model):
    """Результат парного сравнения двух документов."""
    source_doc = models.ForeignKey(
        Document, null=True, blank=True, on_delete=models.CASCADE,
        related_name="comparisons_as_source")
    target_doc = models.ForeignKey(
        Document, null=True, blank=True, on_delete=models.CASCADE,
        related_name="comparisons_as_target")
    source_text = models.TextField(blank=True)   # тексты для сравнения без загрузки в базу
    target_text = models.TextField(blank=True)
    exact_jaccard = models.FloatField()
    minhash_jaccard = models.FloatField()
    simhash_hamming_distance = models.PositiveIntegerField()
    matched_spans = models.JSONField(default=list)
    execution_time_ms = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"cmp#{self.pk} exact={self.exact_jaccard:.3f}"


class ExperimentResult(models.Model):
    """Результат прогона лаборатории экспериментов (для графиков)."""
    name = models.CharField(max_length=255, blank=True)
    params = models.JSONField(default=dict)
    results = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.name or f"experiment#{self.pk}"


class ActionLog(models.Model):
    """Запись журнала действий пользователя и системы."""
    action = models.CharField(max_length=64)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"[{self.created_at:%d.%m.%Y %H:%M:%S}] {self.message}"
