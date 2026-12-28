from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

app_name = 'accounts'

urlpatterns = [
    # Auth
    path('register/', views.register, name='register'),
    path('login/', auth_views.LoginView.as_view(
        template_name='accounts/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    # Password reset (console email backend in dev)
    path('password-reset/', auth_views.PasswordResetView.as_view(
        template_name='accounts/password_reset.html',
        email_template_name='accounts/password_reset_email.html',
        success_url=reverse_lazy('accounts:password_reset_done')),
        name='password_reset'),
    path('password-reset/done/', auth_views.PasswordResetDoneView.as_view(
        template_name='accounts/password_reset_done.html'),
        name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='accounts/password_reset_confirm.html',
        success_url=reverse_lazy('accounts:password_reset_complete')),
        name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(
        template_name='accounts/password_reset_complete.html'),
        name='password_reset_complete'),

    # Customer area
    path('account/', views.dashboard, name='dashboard'),
    path('account/orders/', views.order_history, name='orders'),
    path('account/orders/data/', views.order_history_data, name='orders_data'),
    path('account/wishlist/', views.wishlist, name='wishlist'),
    path('account/wishlist/toggle/', views.wishlist_toggle, name='wishlist_toggle'),
    path('account/addresses/', views.addresses, name='addresses'),
    path('account/addresses/new/', views.address_form, name='address_new'),
    path('account/addresses/<int:pk>/edit/', views.address_form, name='address_edit'),
    path('account/addresses/<int:pk>/delete/', views.address_delete, name='address_delete'),
    path('account/profile/', views.profile_edit, name='profile'),
]
