from django.shortcuts import render
from rest_framework import viewsets, status, mixins
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.db import transaction
from django.shortcuts import get_object_or_404
from .models import Category, Product, Address, Cart, CartItem, Order, OrderItem, Payment
from .serializers import (
    CategorySerializer, ProductSerializer,
    AddressSerializer, CartSerializer, CartItemSerializer,
    OrderSerializer, OrderItemSerializer, PaymentSerializer
)
from .permissions import IsAdminOrReadOnly

class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAdminOrReadOnly]
    filter_backends = []
    lookup_field = "slug"

class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.filter(is_active=True).select_related("category")
    serializer_class = ProductSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["category", "is_active"]
    search_fields = ["title", "description"]
    ordering_fields = ["price", "created_at", "title"]
    lookup_field = "slug"

class AddressViewSet(viewsets.ModelViewSet):
    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class CartViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    def list(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        return Response(CartSerializer(cart).data)

    @action(detail=False, methods=["post"])
    def add(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        product_id = request.data.get("product")
        qty = int(request.data.get("quantity", 1))
        if not product_id:
            return Response({"detail": "product is required"}, status=400)
        item, created = CartItem.objects.get_or_create(cart=cart, product_id=product_id)
        item.quantity = item.quantity + qty if not created else qty
        item.save()
        return Response(CartSerializer(cart).data)

    @action(detail=False, methods=["post"])
    def update_item(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        item_id = request.data.get("item_id")
        qty = int(request.data.get("quantity", 1))
        item = get_object_or_404(CartItem, id=item_id, cart=cart)
        item.quantity = max(1, qty)
        item.save()
        return Response(CartSerializer(cart).data)

    @action(detail=False, methods=["post"])
    def remove(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        item_id = request.data.get("item_id")
        get_object_or_404(CartItem, id=item_id, cart=cart).delete()
        return Response(CartSerializer(cart).data)

class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
       
        qs = Order.objects.all().select_related("address").prefetch_related("items")
        if not self.request.user.is_staff:
            qs = qs.filter(user=self.request.user)
        return qs

class CheckoutViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def create(self, request):
        """
        إنشاء طلب من السلة + حجز المخزون بشكل بسيط + دفع تجريبي (dummy).
        payload المتوقع:
        { "address_id": 1 }
        """
        user = request.user
        cart, _ = Cart.objects.get_or_create(user=user)
        if cart.items.count() == 0:
            return Response({"detail": "Cart is empty"}, status=400)

        address_id = request.data.get("address_id")
        address = get_object_or_404(Address, id=address_id, user=user)

       
        total = 0
        for item in cart.items.select_related("product"):
            if item.quantity > item.product.stock:
                return Response({"detail": f"Not enough stock for {item.product.title}"}, status=400)
            total += item.subtotal

        order = Order.objects.create(user=user, address=address, total=total)

        for item in cart.items.select_related("product"):
            p = item.product
            p.stock -= item.quantity
            p.save()
            OrderItem.objects.create(
                order=order, product=p, title=p.title, price=p.price, quantity=item.quantity
            )

        payment = Payment.objects.create(order=order, amount=total, status=Payment.Status.SUCCESS,
                                         provider="DUMMY", transaction_id="TXN-TEST-123")

        cart.items.all().delete()  

        return Response({
            "order": OrderSerializer(order).data,
            "payment": PaymentSerializer(payment).data
        }, status=status.HTTP_201_CREATED)
