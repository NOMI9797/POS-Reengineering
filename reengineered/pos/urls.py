"""
URL configuration for pos project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, reverse_lazy
from django.contrib.auth import views as auth_views
from pos import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('login/', auth_views.LoginView.as_view(template_name='core/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('', views.home, name='home'),
    path('checkout/', views.checkout, name='checkout'),
    path('checkout/receipt/<int:sale_id>/', views.receipt, name='receipt'),
    path('categories/', views.categories, name='categories'),
    path('members/', views.members, name='members'),
    path('products/', views.products, name='products'),
    path('inventory/understock/', views.understock, name='understock'),
    path('discounts/', views.discounts, name='discounts'),
    path('reports/', views.reports, name='reports'),
]
