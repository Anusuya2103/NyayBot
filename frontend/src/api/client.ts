import axios from 'axios';

// Use Vite's import.meta.env
const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  withCredentials: true, // Add this for cookies if you're using them
});

// Request interceptor to add token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('access_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor for token refresh
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    
    // Only try to refresh on 401 errors and if we haven't retried yet
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      
      // Check if we have a refresh token
      const refreshToken = localStorage.getItem('refresh_token');
      
      // If no refresh token, redirect to login immediately
      if (!refreshToken) {
        console.warn('No refresh token available, redirecting to login');
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        window.location.href = '/login';
        return Promise.reject(error);
      }
      
      try {
        console.log('Attempting to refresh token...');
        const response = await api.post('/auth/refresh', { 
          refresh_token: refreshToken 
        });
        
        const { access_token, refresh_token: newRefreshToken } = response.data;
        
        // Update tokens
        localStorage.setItem('access_token', access_token);
        if (newRefreshToken) {
          localStorage.setItem('refresh_token', newRefreshToken);
        }
        
        // Retry the original request with new token
        originalRequest.headers.Authorization = `Bearer ${access_token}`;
        return api(originalRequest);
      } catch (refreshError) {
        console.error('Refresh token failed:', refreshError);
        // Clear tokens and redirect to login
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        window.location.href = '/login';
        return Promise.reject(refreshError);
      }
    }
    
    return Promise.reject(error);
  }
);

export const authApi = {
  register: (data: { email: string; password: string; full_name: string }) =>
    api.post('/auth/register', data),
  login: (data: { email: string; password: string }) =>
    api.post('/auth/login', data),
  logout: () => api.post('/auth/logout'),
  me: () => api.get('/auth/me'),
};

export const chatApi = {
  sendMessage: (data: { message: string; language?: string; session_id?: string }) =>
    api.post('/chat', data),
  getHistory: (params?: { limit?: number; offset?: number }) =>
    api.get('/chat/history', { params }),
  getSession: (sessionId: string) =>
    api.get(`/chat/${sessionId}`),
  deleteSession: (sessionId: string) =>
    api.delete(`/chat/${sessionId}`),
};

export const voiceApi = {
  uploadVoice: (file: File, language?: string) => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('language', language || 'en');
    return api.post('/voice/upload', formData, {
      headers: {
        // Don't set Content-Type - let the browser set it with the proper boundary
      },
    });
  },
  processVoice: (data: { audio_data?: string; audio_url?: string; language?: string }) =>
    api.post('/voice/process', data),
};

export const authorityApi = {
  search: (params: {
    query?: string;
    state?: string;
    district?: string;
    authority_type?: string;
    limit?: number;
    offset?: number;
  }) => api.get('/authorities/search', { params }),
  getById: (id: string) => api.get(`/authorities/${id}`),
};

export default api;