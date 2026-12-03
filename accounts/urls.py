from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('', views.home_redirect, name='home'),

    path('workers/', views.worker_list, name='worker_list'),
    path('workers/create/', views.create_worker, name='create_worker'),
    path('workers/<int:worker_id>/reset-password/', views.reset_password, name='reset_password'),
    path('workers/<int:worker_id>/edit/', views.edit_worker, name='edit_worker'),
    path('workers/<int:worker_id>/toggle/', views.toggle_worker, name='toggle_worker'),
]