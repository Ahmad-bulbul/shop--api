from django.contrib import admin
from .models import Category, Product, ProductImage, Address, Cart, CartItem, Order, OrderItem, Payment

class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    inlines = [ProductImageInline]
    list_display = ("title", "category", "price",)
    search_fields = ("title",)
    list_filter = ("category", "is_active")

admin.site.register(Category)
admin.site.register(Address)
admin.site.register(Cart)
admin.site.register(CartItem)
admin.site.register(Order)
admin.site.register(OrderItem)
admin.site.register(Payment)
