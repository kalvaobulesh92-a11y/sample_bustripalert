import React from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import PublicLayout from "./layouts/PublicLayout";
import DashboardLayout from "./layouts/DashboardLayout";
import ProtectedRoute from "./routes/ProtectedRoute";

import HomePage from "./pages/public/HomePage";
import AboutPage from "./pages/public/AboutPage";
import HowItWorksPage from "./pages/public/HowItWorksPage";
import PublicSearchPage from "./pages/public/PublicSearchPage";
import ContactPage from "./pages/public/ContactPage";
import LoginPage from "./pages/public/LoginPage";
import RegisterPage from "./pages/public/RegisterPage";

import CustomerDashboardPage from "./pages/customer/CustomerDashboardPage";
import CustomerSearchPage from "./pages/customer/CustomerSearchPage";
import BusDetailsPage from "./pages/customer/BusDetailsPage";
import SeatSelectionPage from "./pages/customer/SeatSelectionPage";
import BookingCheckoutPage from "./pages/customer/BookingCheckoutPage";
import MyBookingsPage from "./pages/customer/MyBookingsPage";
import ActiveJourneyPage from "./pages/customer/ActiveJourneyPage";
import LiveTrackingPage from "./pages/customer/LiveTrackingPage";
import JourneyProtectionPage from "./pages/customer/JourneyProtectionPage";
import AIAssistantPage from "./pages/customer/AIAssistantPage";
import NotificationsPage from "./pages/customer/NotificationsPage";
import MessagesPage from "./pages/customer/MessagesPage";
import SupportPage from "./pages/customer/SupportPage";
import ProfilePage from "./pages/customer/ProfilePage";

import OperatorDashboardPage from "./pages/operator/OperatorDashboardPage";
import OperatorFleetPage from "./pages/operator/OperatorFleetPage";
import OperatorBusFormPage from "./pages/operator/OperatorBusFormPage";
import { OperatorJourneyDetailPage, OperatorJourneysPage } from "./pages/operator/OperatorJourneysPage";
import OperatorCreateJourneyPage from "./pages/operator/OperatorCreateJourneyPage";
import OperatorTrackingPage from "./pages/operator/OperatorTrackingPage";
import OperatorBookingsPage from "./pages/operator/OperatorBookingsPage";
import OperatorProfilePage from "./pages/operator/OperatorProfilePage";

import AdminDashboardPage from "./pages/admin/AdminDashboardPage";
import InternalDemoPage from "./pages/demo/InternalDemoPage";

export default function App() {
  return (
    <Routes>
      {/* Public Website */}
      <Route element={<PublicLayout />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="/how-it-works" element={<HowItWorksPage />} />
        <Route path="/search" element={<PublicSearchPage />} />
        <Route path="/contact" element={<ContactPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
      </Route>

      {/* Customer Dashboard */}
      <Route
        path="/customer"
        element={
          <ProtectedRoute allowedRoles={["CUSTOMER"]}>
            <DashboardLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<CustomerDashboardPage />} />
        <Route path="search" element={<CustomerSearchPage />} />
        <Route path="buses/:id" element={<BusDetailsPage />} />
        <Route path="buses/:id/seats" element={<SeatSelectionPage />} />
        <Route path="booking" element={<BookingCheckoutPage />} />
        <Route path="checkout" element={<BookingCheckoutPage />} />
        <Route path="bookings" element={<MyBookingsPage />} />
        <Route path="active-journey" element={<ActiveJourneyPage />} />
        <Route path="tracking" element={<LiveTrackingPage />} />
        <Route path="protection" element={<JourneyProtectionPage />} />
        <Route path="assistant" element={<AIAssistantPage />} />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route path="messages" element={<MessagesPage />} />
        <Route path="support" element={<SupportPage />} />
        <Route path="profile" element={<ProfilePage />} />
      </Route>

      {/* Operator Dashboard */}
      <Route
        path="/operator"
        element={
          <ProtectedRoute allowedRoles={["OPERATOR"]}>
            <DashboardLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<OperatorDashboardPage />} />
        <Route path="fleet" element={<OperatorFleetPage />} />
        <Route path="fleet/add" element={<OperatorBusFormPage mode="create" />} />
        <Route path="fleet/:id" element={<OperatorBusFormPage mode="details" />} />
        <Route path="fleet/:id/edit" element={<OperatorBusFormPage mode="edit" />} />
        <Route path="journeys" element={<OperatorJourneysPage />} />
        <Route path="journeys/create" element={<OperatorCreateJourneyPage />} />
        <Route path="journeys/:id" element={<OperatorJourneyDetailPage />} />
        <Route path="tracking" element={<OperatorTrackingPage />} />
        <Route path="bookings" element={<OperatorBookingsPage />} />
        <Route path="profile" element={<OperatorProfilePage />} />
      </Route>

      {/* Admin Dashboard */}
      <Route
        path="/admin"
        element={
          <ProtectedRoute allowedRoles={["ADMIN"]}>
            <DashboardLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<AdminDashboardPage section="overview" />} />
        <Route path="customers" element={<AdminDashboardPage section="customers" />} />
        <Route path="operators" element={<AdminDashboardPage section="operators" />} />
        <Route path="fleet" element={<AdminDashboardPage section="fleet" />} />
        <Route path="geography" element={<AdminDashboardPage section="geography" />} />
        <Route path="journeys" element={<AdminDashboardPage section="journeys" />} />
        <Route path="bookings" element={<AdminDashboardPage section="bookings" />} />
        <Route path="payments" element={<AdminDashboardPage section="payments" />} />
        <Route path="support" element={<AdminDashboardPage section="support" />} />
        <Route path="reports" element={<AdminDashboardPage section="reports" />} />
        <Route path="audit-logs" element={<AdminDashboardPage section="audit-logs" />} />
      </Route>

      {/* Internal Demo Control Dashboard (DEMO role strictly isolated) */}
      <Route
        path="/internal-demo"
        element={
          <ProtectedRoute allowedRoles={["DEMO"]}>
            <DashboardLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<InternalDemoPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
