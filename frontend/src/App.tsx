import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AnimatePresence, motion } from 'framer-motion';
import { Layout } from './components/layout/Layout';
import { ErrorBoundary } from './components/common/ErrorBoundary';
import { Home } from './pages/Home';
import { Chat } from './pages/Chat';
import { Login } from './pages/Login';
import { Register } from './pages/Register';
import { Authorities } from './pages/Authorities';
import { History } from './pages/History';
import { Voice } from './pages/Voice';
import { useAuthStore } from './store/authStore';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
      staleTime: 5 * 60 * 1000,
    },
  },
});

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated } = useAuthStore();
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
};

const PageTransition: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const location = useLocation();
  return (
    <AnimatePresence mode="wait">
      <motion.div
        key={location.pathname}
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -20 }}
        transition={{ duration: 0.2, ease: 'easeInOut' }}
      >
        {children}
      </motion.div>
    </AnimatePresence>
  );
};

function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <Router>
          <Routes>
            <Route path="/login" element={
              <PageTransition><Login /></PageTransition>
            } />
            <Route path="/register" element={
              <PageTransition><Register /></PageTransition>
            } />
            <Route path="/" element={<Layout />}>
              <Route index element={
                <PageTransition><Home /></PageTransition>
              } />
              <Route path="chat" element={
                <ProtectedRoute>
                  <PageTransition><Chat /></PageTransition>
                </ProtectedRoute>
              } />
              <Route path="authorities" element={
                <ProtectedRoute>
                  <PageTransition><Authorities /></PageTransition>
                </ProtectedRoute>
              } />
              <Route path="history" element={
                <ProtectedRoute>
                  <PageTransition><History /></PageTransition>
                </ProtectedRoute>
              } />
              <Route path="voice" element={
                <ProtectedRoute>
                  <PageTransition><Voice /></PageTransition>
                </ProtectedRoute>
              } />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Router>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}

export default App;