// frontend/src/main.jsx - VERSION MISE À JOUR AVEC MESSAGERIE
import React from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import ProtectedRoute from './components/ProtectedRoute'

import App from './App'
import ExpertLayout from './Layouts/ExpertLayout'
import HomePage from './Pages/HomePage'
import SearchPage from './Pages/SearchPage'
import AdvancedSearchPage from './Pages/AdvancedSearchPage'
import EncyclopediaPage from './Pages/EncyclopediaPageNew'
import VehiclePage from './Pages/VehiclePage'
import LoginPage from './Pages/LoginPage'
import RegisterPage from './Pages/RegisterPage'
import ProfilePage from './Pages/ProfilePage'
import FavoritesPage from './Pages/FavoritesPage'
import AssistedRequestPage from './Pages/AssistedRequestPage'
import AssistedRequestDetailPage from './Pages/AssistedRequestDetailPage'
import ExpertDashboard from './Pages/ExpertDashboard'
import ExpertRequestDetailPage from './Pages/ExpertRequestDetailPage'
import ExpertRequestsPage from './Pages/ExpertRequestsPage'
import ExpertVehicleSearchPage from './Pages/ExpertVehicleSearchPage'
import ExpertMarketPage from './Pages/ExpertMarketPage'
import ExpertMissionsPage from './Pages/ExpertMissionsPage'
import TinderProposalsPage from './Pages/TinderProposalsPage'
import AdminDashboard from './Pages/AdminDashboard'
import MessagesPage from './Pages/MessagesPage'
import ConversationPage from './Pages/ConversationPage'
import CotationPage from './Pages/CotationPage'
import './styles.css'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
    },
  },
})

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <Routes>
            {/* Routes Expert - Layout séparé */}
            <Route element={<ExpertLayout />}>
              <Route
                path="/expert"
                element={
                  <ProtectedRoute requiredRole="EXPERT">
                    <ExpertDashboard />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/expert/market"
                element={
                  <ProtectedRoute requiredRole="EXPERT">
                    <ExpertMarketPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/expert/missions"
                element={
                  <ProtectedRoute requiredRole="EXPERT">
                    <ExpertMissionsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/expert/search"
                element={
                  <ProtectedRoute requiredRole="EXPERT">
                    <AdvancedSearchPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/expert/requests"
                element={
                  <ProtectedRoute requiredRole="EXPERT">
                    <ExpertRequestsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/expert/requests/:requestId"
                element={
                  <ProtectedRoute requiredRole="EXPERT">
                    <ExpertRequestDetailPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/expert/requests/:requestId/search"
                element={
                  <ProtectedRoute requiredRole="EXPERT">
                    <ExpertVehicleSearchPage />
                  </ProtectedRoute>
                }
              />
              {/* Messagerie et profil pour experts */}
              <Route
                path="/expert/messages"
                element={
                  <ProtectedRoute requiredRole="EXPERT">
                    <MessagesPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/expert/messages/:conversationId"
                element={
                  <ProtectedRoute requiredRole="EXPERT">
                    <ConversationPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/expert/profile"
                element={
                  <ProtectedRoute requiredRole="EXPERT">
                    <ProfilePage />
                  </ProtectedRoute>
                }
              />
            </Route>

            {/* Routes Particuliers - Layout classique */}
            <Route path="/" element={<App />}>
              {/* Routes publiques */}
              <Route index element={<HomePage />} />
              <Route path="/search" element={<AdvancedSearchPage />} />
              <Route path="/encyclopedia" element={<EncyclopediaPage />} />
              <Route path="/cotation" element={<CotationPage />} />
              <Route path="/vehicle/:id" element={<VehiclePage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route path="/admin" element={<AdminDashboard />} />

              {/* Routes protégées - Utilisateur connecté */}
              <Route
                path="/profile"
                element={
                  <ProtectedRoute>
                    <ProfilePage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/favorites"
                element={
                  <ProtectedRoute>
                    <FavoritesPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/messages"
                element={
                  <ProtectedRoute>
                    <MessagesPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/messages/:conversationId"
                element={
                  <ProtectedRoute>
                    <ConversationPage />
                  </ProtectedRoute>
                }
              />

              {/* Routes protégées - Mode Assisté Client */}
              <Route
                path="/assisted"
                element={
                  <ProtectedRoute>
                    <AssistedRequestPage />
                  </ProtectedRoute>
                }
              />

              {/* Route détail demande assistée */}
              <Route
                path="/assisted/:requestId"
                element={
                  <ProtectedRoute>
                    <AssistedRequestDetailPage />
                  </ProtectedRoute>
                }
              />

              {/* Routes protégées - Tinder client */}
              <Route
                path="/assisted/requests/:requestId/tinder"
                element={
                  <ProtectedRoute>
                    <TinderProposalsPage />
                  </ProtectedRoute>
                }
              />
            </Route>
          </Routes>
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>
)