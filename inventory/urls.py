from django.urls import path
from . import views

urlpatterns = [
    path('warehouse/', views.warehouse_list, name='warehouse_list'),
    path('warehouse/add/', views.product_add, name='product_add'),
    path('warehouse/<int:pk>/edit/', views.product_edit, name='product_edit'),
    path('warehouse/<int:pk>/delete/', views.product_delete, name='product_delete'),
    path('warehouse/<int:pk>/qr/', views.product_qr, name='product_qr'),
    
    path('shop-items/', views.shop_items_list, name='shop_items_list'),
    path('worker/scan/', views.worker_scan, name='worker_scan'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('warehouse/print-all-qr/', views.print_all_qr, name='print_all_qr'),
    path('product/<int:pk>/qr-print/', views.product_qr_print, name='product_qr_print'),
    path('api/scan/', views.api_scan_product, name='api_scan_product'),
    path('api/shop-stock/', views.api_shop_stock, name='api_shop_stock'),
    path('shop/sell/', views.sell_product, name='sell_product'),
    path('sold-items/', views.sold_items_list, name='sold_items_list'),
]