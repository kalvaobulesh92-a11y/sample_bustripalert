"""Admin Dashboard API URLs."""

from django.urls import path
from apps.accounts.admin_views import (
    AdminAuditLogListView,
    AdminBookingListView,
    AdminBusListView,
    AdminBusVerifyView,
    AdminCustomerListView,
    AdminCustomerToggleView,
    AdminGeographyStopsView,
    AdminJourneyEligibilityView,
    AdminJourneyListView,
    AdminLocationApprovalReviewView,
    AdminOperatorListView,
    AdminOperatorVerifyView,
    AdminOverviewView,
    AdminPaymentListView,
    AdminReportsView,
    AdminSupportListView,
    AdminSupportUpdateView,
)

urlpatterns = [
    path("overview/", AdminOverviewView.as_view(), name="admin-overview"),
    path("customers/", AdminCustomerListView.as_view(), name="admin-customers"),
    path("customers/<int:pk>/", AdminCustomerToggleView.as_view(), name="admin-customer-toggle"),
    path("operators/", AdminOperatorListView.as_view(), name="admin-operators"),
    path("operators/<int:pk>/verify/", AdminOperatorVerifyView.as_view(), name="admin-operator-verify"),
    path("buses/", AdminBusListView.as_view(), name="admin-buses"),
    path("buses/<int:pk>/verify/", AdminBusVerifyView.as_view(), name="admin-bus-verify"),
    path("geography/", AdminGeographyStopsView.as_view(), name="admin-geography"),
    path("geography/approvals/<int:pk>/review/", AdminLocationApprovalReviewView.as_view(), name="admin-location-review"),
    path("journeys/", AdminJourneyListView.as_view(), name="admin-journeys"),
    path("journeys/<int:pk>/eligibility/", AdminJourneyEligibilityView.as_view(), name="admin-journey-eligibility"),
    path("bookings/", AdminBookingListView.as_view(), name="admin-bookings"),
    path("payments/", AdminPaymentListView.as_view(), name="admin-payments"),
    path("support/", AdminSupportListView.as_view(), name="admin-support"),
    path("support/<int:pk>/update/", AdminSupportUpdateView.as_view(), name="admin-support-update"),
    path("reports/", AdminReportsView.as_view(), name="admin-reports"),
    path("audit-logs/", AdminAuditLogListView.as_view(), name="admin-audit-logs"),
]
