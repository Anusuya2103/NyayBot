import { useEffect } from 'react';
import { useAuthStore } from '../store/authStore';
import { authApi } from '../api/client';

export const useAuth = () => {
  const { user, isAuthenticated, isLoading, setUser, setAuthenticated, setLoading, logout } = useAuthStore();

  useEffect(() => {
    const initAuth = async () => {
      const token = localStorage.getItem('access_token');
      if (token) {
        try {
          const response = await authApi.me();
          setUser(response.data);
          setAuthenticated(true);
        } catch (error) {
          logout();
        }
      }
      setLoading(false);
    };

    initAuth();
  }, []);

  return {
    user,
    isAuthenticated,
    isLoading,
    logout,
  };
};