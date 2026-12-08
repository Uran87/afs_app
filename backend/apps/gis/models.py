from django.contrib.gis.db import models


class MapFeature(models.Model):
    class Layer(models.TextChoices):
        BASE = "base", "Базовая карта"
        REGIONS = "regions", "Регионы"
        EXTRA = "extra", "Дополнительный слой"

    layer = models.CharField(
        "Слой",
        max_length=32,
        choices=Layer.choices,
        default=Layer.BASE,
        db_index=True,
    )
    name = models.CharField("Название", max_length=255)
    kind = models.CharField("Тип объекта", max_length=64, blank=True)
    geometry = models.GeometryField("Геометрия", srid=4326, spatial_index=True)
    properties = models.JSONField("Свойства", default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Объект карты"
        verbose_name_plural = "Объекты карты"
        ordering = ["layer", "name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.get_layer_display()})"


class SensitiveObject(models.Model):
    class Secrecy(models.TextChoices):
        REGIME = "regime", "Режимный"
        SPECIAL = "special", "Особорежимный"
        INFRASTRUCTURE = "infrastructure", "Инфраструктура Конторы"

    name = models.CharField("Название", max_length=255)
    category = models.CharField("Категория", max_length=128, blank=True)
    secrecy_level = models.CharField(
        "Уровень",
        max_length=32,
        choices=Secrecy.choices,
        default=Secrecy.REGIME,
    )
    geometry = models.GeometryField("Геометрия", srid=4326, spatial_index=True)
    min_zoom = models.PositiveSmallIntegerField(
        "Минимальный zoom для показа",
        default=11,
    )
    active = models.BooleanField("Активен", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Режимный объект"
        verbose_name_plural = "Режимные объекты"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
