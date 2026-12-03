from django.db import models
from django.contrib.auth.models import User


class Product(models.Model):
    box_id = models.CharField(max_length=20, unique=True, editable=False)
    name = models.CharField(max_length=200)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    category = models.CharField(max_length=100)
    quantity = models.IntegerField()
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, default='warehouse')
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.box_id:
            last = Product.objects.order_by('-id').first()
            if last:
                last_id = int(last.box_id.split('-')[1])
                self.box_id = f"BOX-{last_id + 1:04d}"
            else:
                self.box_id = "BOX-0001"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.box_id})"


class ShopItem(models.Model):
    product = models.OneToOneField(Product, on_delete=models.CASCADE)
    scanned_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    scanned_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.product.name} in Shop"


class SoldItem(models.Model):
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True)
    product_name = models.CharField(max_length=200, blank=True)
    quantity_sold = models.IntegerField()
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    sold_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    sold_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.quantity_sold} x {self.product_name} for ₹{self.total_price}"