export const APP_NAME = 'NyayBot';
export const APP_TAGLINE = 'AI-Powered Legal Assistance';
export const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';

export const ROUTES = {
  HOME: '/',
  CHAT: '/chat',
  HISTORY: '/history',
  VOICE: '/voice',
  AUTHORITIES: '/authorities',
  LOGIN: '/login',
  REGISTER: '/register',
} as const;

export const TOKEN_KEYS = {
  ACCESS: 'access_token',
  REFRESH: 'refresh_token',
} as const;

export const QUERY_KEYS = {
  CHAT_HISTORY: 'chatHistory',
  CHAT_SESSION: 'chatSession',
  AUTHORITIES: 'authorities',
  USER_ME: 'userMe',
} as const;

export const SUGGESTED_QUESTIONS = [
  'How do I file a consumer complaint?',
  'What is the RTI Act and how to use it?',
  'How to get protection from domestic violence?',
  'What are my rights as an employee?',
  'How to file an FIR in India?',
  'What is the Consumer Protection Act?',
] as const;
