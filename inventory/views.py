from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.views.decorators.cache import never_cache
from .models import Product, ShopItem , SoldItem
from .utils import generate_qr_code
import qrcode
from io import BytesIO
from django.db.models import Sum
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.utils.dateparse import parse_date
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json
from datetime import datetime, time
from django.utils.dateparse import parse_date
from django.db import transaction
from django.db.models import Sum, Min, OuterRef, Subquery
# ---------- Admin Views ----------

# ---------- Dashboard View ----------
from django.db.models import Sum, F, DecimalField
from django.db.models.functions import Coalesce

@never_cache
@login_required
def dashboard(request):
    if not request.user.is_superuser:
        return redirect('login')

    # 1. Main Stats (Total Boxes)
    warehouse_items = Product.objects.filter(status='warehouse').count()
    total_scanned = ShopItem.objects.count()
    total_workers = User.objects.filter(is_superuser=False, is_active=True).count()
    
    # 2. Total Inventory Value (Warehouse)
    total_value = Product.objects.filter(status='warehouse').aggregate(
        total=Coalesce(
            Sum(F('price') * F('quantity'), output_field=DecimalField()), 
            0,
            output_field=DecimalField()
        )
    )['total']

    total_shop_value = Product.objects.filter(status='shop').aggregate(
        total=Coalesce(
            Sum(F('price') * F('quantity'), output_field=DecimalField()), 
            0,
            output_field=DecimalField()
        )
    )['total']

    # 3. Recent Warehouse Additions
    recent_warehouse = Product.objects.filter(status='warehouse').order_by('-created_at')[:5]

    # 4. Recent Shop Scans
    recent_shops = ShopItem.objects.all().select_related('product', 'scanned_by').order_by('-scanned_at')[:5]

    return render(request, 'inventory/dashboard.html', {
        'warehouse_items': warehouse_items,
        'total_scanned': total_scanned,
        'total_workers': total_workers,
        'total_value': total_value,
        'recent_warehouse': recent_warehouse,
        'recent_shops': recent_shops,
        'total_shop_value': total_shop_value,
    })



@never_cache
@login_required
def warehouse_list(request):
    if not request.user.is_superuser:
        return redirect('login')
    
    products = Product.objects.filter(status='warehouse').order_by('id')
    
    # --- 1. FILTERING LOGIC ---
    search_query = request.GET.get('search', '')
    name_query = request.GET.get('name_filter', '') # NEW: Name filter
    category_query = request.GET.get('category', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')

    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) | Q(box_id__icontains=search_query)
        )
    
    # NEW: Exact match for Name dropdown
    if name_query:
        products = products.filter(name=name_query)

    if category_query:
        products = products.filter(category=category_query)
        
    if date_from:
        products = products.filter(created_at__gte=parse_date(date_from))
        
    if date_to:
        products = products.filter(created_at__lte=parse_date(date_to))

    # --- 2. PAGINATION LOGIC ---
    per_page = request.GET.get('per_page', '25')
    
    if per_page == 'all':
        total_items = products.count()
        page_obj = products
    else:
        per_page = int(per_page) if per_page.isdigit() else 25
        paginator = Paginator(products, per_page)
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)
        total_items = products.count()

    # --- 3. GET NAMES & CATEGORIES FOR DROPDOWNS ---
    names = Product.objects.filter(status='warehouse').values_list('name', flat=True).distinct().order_by('name')
    categories = Product.objects.filter(status='warehouse').values_list('category', flat=True).distinct().order_by('category')

    return render(request, 'inventory/warehouse_list.html', {
        'products': page_obj, 
        'total_items': total_items,
        'names': names, # Pass names to template
        'categories': categories,
        'search_query': search_query,
        'name_query': name_query, # Pass selected name to keep dropdown active
        'category_query': category_query,
        'date_from': date_from,
        'date_to': date_to,
        'per_page': per_page,
    })


@never_cache
@login_required
def product_add(request):
    if not request.user.is_superuser:
        return redirect('login')
    
    if request.method == 'POST':
        name = request.POST.get('name')
        price = request.POST.get('price')
        category = request.POST.get('category')
        quantity = int(request.POST.get('quantity', 1))
        description = request.POST.get('description')
        
        # NEW: Get the number of boxes (default to 1 if not provided)
        num_boxes = int(request.POST.get('num_boxes', 1))
        
        if not name or not price or not category or not quantity:
            messages.error(request, "All fields except description are required.")
        else:
            # Loop to create the number of boxes requested
            for _ in range(num_boxes):
                product = Product(
                    name=name, 
                    price=price, 
                    category=category,
                    quantity=quantity, 
                    description=description
                )
                product.save()
                
            messages.success(request, f"Successfully added {num_boxes} box(es) of '{name}'.")
            return redirect('warehouse_list')
            
    return render(request, 'inventory/product_form.html')

@never_cache
@login_required
def product_edit(request, pk):
    if not request.user.is_superuser:
        return redirect('login')
        
    product = get_object_or_404(Product, pk=pk)
    
    if request.method == 'POST':
        product.name = request.POST.get('name')
        product.price = request.POST.get('price')
        product.category = request.POST.get('category')
        product.quantity = request.POST.get('quantity')
        product.description = request.POST.get('description')
        product.save()
        messages.success(request, "Product updated.")
        return redirect('warehouse_list')

    return render(request, 'inventory/product_form.html', {'product': product})

@never_cache
@login_required
def product_delete(request, pk):
    if not request.user.is_superuser:
        return redirect('login')
        
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        product.delete()
        messages.success(request, "Product deleted permanently.")
        return redirect('warehouse_list')
    return render(request, 'inventory/product_confirm_delete.html', {'product': product})

@never_cache
@login_required
def product_qr(request, pk):
    if not request.user.is_superuser:
        return redirect('login')
        
    product = get_object_or_404(Product, pk=pk)
    
    # Generate QR directly to browser
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(product.box_id)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    response = HttpResponse(content_type="image/png")
    img.save(response, "PNG")
    return response


# ---------- Shop & Worker Views ----------
@never_cache
@login_required
def shop_items_list(request):
    if not request.user.is_superuser:
        return redirect('login')
        
    # Start with base query
    items = ShopItem.objects.filter(product__status='shop').order_by('-scanned_at')
    
    # --- 1. FILTERING LOGIC ---
    search_query = request.GET.get('search', '')
    name_query = request.GET.get('name_filter', '')
    category_query = request.GET.get('category', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')

    if search_query:
        items = items.filter(
            Q(product__name__icontains=search_query) | Q(product__box_id__icontains=search_query)
        )
    
    if name_query:
        items = items.filter(product__name=name_query)

    if category_query:
        items = items.filter(product__category=category_query)
        
    if date_from:
        items = items.filter(scanned_at__gte=parse_date(date_from))
        
    if date_to:
        items = items.filter(scanned_at__lte=parse_date(date_to))

    # 🟢 NEW: CALCULATE SUMMARY CARDS (Must be AFTER filters, BEFORE pagination)
    total_boxes = items.count()
    
    # Calculate total quantity
    total_quantity = items.aggregate(total=Sum('product__quantity'))['total'] or 0
    
    # Calculate Total Amount (price * quantity)
    total_amount = 0
    for item in items:
        total_amount += float(item.product.price) * item.product.quantity

    # --- 2. PAGINATION LOGIC ---
    per_page = request.GET.get('per_page', '25')
    
    if per_page == 'all':
        total_shop_items = items.count() # This is what shows "Total in shop: X"
        page_obj = items
    else:
        per_page = int(per_page) if per_page.isdigit() else 25
        paginator = Paginator(items, per_page)
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)
        total_shop_items = items.count()

    # --- 3. GET NAMES & CATEGORIES FOR DROPDOWNS ---
    names = Product.objects.filter(status='shop').values_list('name', flat=True).distinct().order_by('name')
    categories = Product.objects.filter(status='shop').values_list('category', flat=True).distinct().order_by('category')

    return render(request, 'inventory/shop_items.html', {
        'items': page_obj, 
        'total_shop_items': total_shop_items,
        'total_boxes': total_boxes,       # 👈 Now reflects filters
        'total_quantity': total_quantity, # 👈 Now reflects filters
        'total_amount': total_amount,     # 👈 Now reflects filters
        'names': names,
        'categories': categories,
        'search_query': search_query,
        'name_query': name_query,
        'category_query': category_query,
        'date_from': date_from,
        'date_to': date_to,
        'per_page': per_page,
    })


@never_cache
@login_required
def worker_scan(request):
    if request.user.is_superuser:
        return redirect('warehouse_list')
        
    if request.method == 'POST':
        box_id = request.POST.get('box_id')
        try:
            product = Product.objects.get(box_id=box_id)
            if product.status == 'shop':
                messages.error(request, "Already scanned and added to shop!")
            else:
                product.status = 'shop'
                product.save()
                ShopItem.objects.create(product=product, scanned_by=request.user)
                messages.success(request, f"Successfully scanned {product.name}")
        except Product.DoesNotExist:
            messages.error(request, "Invalid QR Code.")
            
        return redirect('worker_scan')

    # --- FILTERING LOGIC ---
    my_items = ShopItem.objects.filter(scanned_by=request.user).order_by('-scanned_at')
    
    search_query = request.GET.get('search', '')
    name_query = request.GET.get('name_filter', '')
    category_query = request.GET.get('category', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')

    if search_query:
        my_items = my_items.filter(
            Q(product__name__icontains=search_query) | Q(product__box_id__icontains=search_query)
        )
    if name_query:
        my_items = my_items.filter(product__name=name_query)
    if category_query:
        my_items = my_items.filter(product__category=category_query)
        
    # FIXED DATE LOGIC HERE
    if date_from:
        my_items = my_items.filter(scanned_at__gte=parse_date(date_from))
    if date_to:
        date_to_obj = datetime.combine(parse_date(date_to), time(23, 59, 59))
        items = items.filter(scanned_at__lte=date_to_obj)

    total_my_scans = my_items.count()

    # --- PAGINATION LOGIC ---
    per_page = request.GET.get('per_page', '25')
    
    if per_page == 'all':
        page_obj = my_items
    else:
        per_page = int(per_page) if per_page.isdigit() else 25
        paginator = Paginator(my_items, per_page)
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)

    # Dropdown data
    my_products = Product.objects.filter(shopitem__scanned_by=request.user)
    names = my_products.values_list('name', flat=True).distinct().order_by('name')
    categories = my_products.values_list('category', flat=True).distinct().order_by('category')

    return render(request, 'inventory/worker_scan.html', {
        'my_items': page_obj, 
        'total_my_scans': total_my_scans,
        'names': names,
        'categories': categories,
        'search_query': search_query,
        'name_query': name_query,
        'category_query': category_query,
        'date_from': date_from,
        'date_to': date_to,
        'per_page': per_page,
    })

@never_cache
@login_required
def print_all_qr(request):
    if not request.user.is_superuser:
        return redirect('login')
        
    # Check if specific IDs were selected
    ids_string = request.GET.get('ids', '')
    
    if ids_string:
        # Split the comma-separated string into a list of integers
        id_list = [int(i) for i in ids_string.split(',') if i.isdigit()]
        # Only get the products with these IDs
        products = Product.objects.filter(id__in=id_list).order_by('box_id')
    else:
        # If no IDs are provided, print all warehouse items
        products = Product.objects.filter(status='warehouse').order_by('box_id')
    
    return render(request, 'inventory/print_all_qr.html', {'products': products})


@never_cache
@login_required
def product_qr_print(request, pk):
    if not request.user.is_superuser:
        return redirect('login')
        
    product = get_object_or_404(Product, pk=pk)
    return render(request, 'inventory/product_qr_print.html', {'product': product})

@never_cache
@login_required
def api_scan_product(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        box_id = data.get('box_id', '').strip()
        
        try:
            product = Product.objects.get(box_id=box_id)
            if product.status == 'shop':
                return JsonResponse({'status': 'error', 'message': f'"{product.name}" is already in the shop!'})
            else:
                product.status = 'shop'
                product.save()
                ShopItem.objects.create(product=product, scanned_by=request.user)
                return JsonResponse({'status': 'success', 'message': f'Successfully scanned {product.name}'})
                
        except Product.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Invalid QR Code / Box ID.'})
            
    return JsonResponse({'status': 'error', 'message': 'Invalid request.'})

# ---------- Sale Logic ----------

@never_cache
@login_required
def api_shop_stock(request):
    """Return names, categories, prices, and total qty."""
    if not request.user.is_superuser:
        return JsonResponse({'status': 'error', 'message': 'Unauthorized'}, status=403)

    data = {}
    for item in ShopItem.objects.filter(product__status='shop').select_related('product'):
        p = item.product
        if p.name not in data:
            data[p.name] = {}
        if p.category not in data[p.name]:
            data[p.name][p.category] = {}
        if str(p.price) not in data[p.name][p.category]:
            data[p.name][p.category][str(p.price)] = 0
            
        # Add the quantity of items inside the box
        data[p.name][p.category][str(p.price)] += p.quantity

    return JsonResponse({
        'names': sorted(data.keys()),
        'by_name': data,
    })

@never_cache
@login_required
def sell_product(request):
    """Handles a sale: FIFO across shop boxes for a given (name, category, price)."""
    if not request.user.is_superuser:
        return JsonResponse({'status': 'error', 'message': 'Unauthorized'}, status=403)

    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Invalid request'}, status=405)

    name = request.POST.get('name', '').strip()
    category = request.POST.get('category', '').strip()
    price_str = request.POST.get('price', '').strip()
    qty_str = request.POST.get('qty_to_sell', '').strip()

    if not name or not category or not price_str or not qty_str.isdigit():
        return JsonResponse({'status': 'error', 'message': 'All fields required; quantity must be a number.'})

    qty_to_sell = int(qty_str)
    if qty_to_sell <= 0:
        return JsonResponse({'status': 'error', 'message': 'Quantity must be greater than 0.'})

    try:
        with transaction.atomic():
            all_shop_items = ShopItem.objects.select_for_update().filter(
                product__status='shop'
            ).select_related('product').order_by('scanned_at')

            # Filter in Python to match Name, Category, AND Price perfectly
            items = [
                item for item in all_shop_items 
                if item.product.name.strip().lower() == name.lower() 
                and item.product.category.strip().lower() == category.lower()
                and str(item.product.price) == price_str
            ]

            total_available = sum(i.product.quantity for i in items)

            if total_available == 0:
                return JsonResponse({'status': 'error', 'message': f'No stock found for {name} / {category} at this price.'})

            if qty_to_sell > total_available:
                return JsonResponse({'status': 'error', 'message': f'Only {total_available} unit(s) available.'})

            remaining = qty_to_sell
            full_boxes = 0
            partial_boxes = 0

            for item in items:
                if remaining <= 0:
                    break
                product = item.product
                take = min(remaining, product.quantity)

                SoldItem.objects.create(
                    product=product,
                    product_name=product.name,
                    quantity_sold=take,
                    total_price=product.price * take,
                    sold_by=request.user,
                )

                remaining -= take
                product.quantity -= take

                if product.quantity == 0:
                    product.status = 'sold'
                    full_boxes += 1
                else:
                    partial_boxes += 1

                product.save(update_fields=['quantity', 'status'])

            msg = f'Sold {qty_to_sell} unit(s) of {name} ({category} @ ₹{price_str}).'
            
            return JsonResponse({'status': 'success', 'message': msg})

    except Exception as e:
        return JsonResponse({'status': 'error', 'message': f'Server error: {str(e)}'})


from django.db.models import Sum, Min

@never_cache
@login_required
def sold_items_list(request):
    if not request.user.is_superuser:
        return redirect('login')

    # 1. Start with base query
    items = SoldItem.objects.all()

    # 2. Get filter values
    search_query = request.GET.get('search', '')
    name_query = request.GET.get('name_filter', '')
    category_query = request.GET.get('category_filter', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')

    # 3. Apply filters BEFORE grouping (This fixes the date bug)
    if search_query:
        items = items.filter(
            Q(product_name__icontains=search_query) | 
            Q(product__box_id__icontains=search_query)
        )
    if name_query:
        items = items.filter(product_name=name_query)
    if category_query:
        items = items.filter(product__category=category_query)
        
    if date_from:
        items = items.filter(sold_at__gte=parse_date(date_from))
    if date_to:
        date_to_obj = datetime.combine(parse_date(date_to), time(23, 59, 59))
        items = items.filter(sold_at__lte=date_to_obj)

    # 4. Subquery for the user who sold
    last_sold_by = SoldItem.objects.filter(
        product=OuterRef('product')
    ).order_by('-sold_at').values('sold_by__username')[:1]

    # 5. Group the filtered data by Box
    grouped_items = items.values(
        'product__box_id', 
        'product_name'
    ).annotate(
        total_qty=Sum('quantity_sold'),
        total_revenue=Sum('total_price'),
        last_sold=Min('sold_at'),
        sold_by_user=Subquery(last_sold_by)
    ).order_by('-last_sold')

    # 6. Calculate Summary Cards
    total_boxes = grouped_items.count()
    total_sold_qty = sum(item['total_qty'] for item in grouped_items)
    total_revenue = sum(item['total_revenue'] for item in grouped_items)

    # 7. Pagination
    per_page = request.GET.get('per_page', '25')
    if per_page == 'all':
        page_obj = grouped_items
        total_items = grouped_items.count()
    else:
        per_page = int(per_page) if per_page.isdigit() else 25
        paginator = Paginator(grouped_items, per_page)
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)
        total_items = grouped_items.count()

    # 8. Dropdown Data (Names and Categories)
    names = SoldItem.objects.values_list('product_name', flat=True).distinct().order_by('product_name')
    # Fetch categories from all sold products
    categories = Product.objects.filter(status='sold').values_list('category', flat=True).distinct().order_by('category')

    return render(request, 'inventory/sold_items.html', {
        'items': page_obj,
        'total_items': total_items,
        'names': names,
        'categories': categories,
        'search_query': search_query,
        'name_query': name_query,
        'category_query': category_query,
        'date_from': date_from,
        'date_to': date_to,
        'per_page': per_page,
        'total_boxes': total_boxes,
        'total_sold_qty': total_sold_qty,
        'total_revenue': total_revenue,
    })