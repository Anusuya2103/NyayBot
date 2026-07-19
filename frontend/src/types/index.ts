export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_verified: boolean;
  is_superuser: boolean;
  created_at: string;
  last_login_at?: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user_id: string;
  email: string;
  full_name: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  citations?: Citation[];
  created_at: string;
  session_id?: string;
}

export interface Citation {
  source: string;
  title?: string;
  url?: string;
  section?: string;
  content?: string;
  act?: string;
  statute?: string;
  relevance?: number;
}

export interface ChatSession {
  id: string;
  title: string;
  language: string;
  messages: ChatMessage[];
  created_at: string;
  updated_at: string;
}

export interface ChatListResponse {
  sessions: ChatSession[];
  total: number;
  limit: number;
  offset: number;
}

export interface Authority {
  id: string;
  name: string;
  type: string;
  department?: string;
  state: string;
  district: string;
  city?: string;
  address?: string;
  pincode?: string;
  phone?: string;
  email?: string;
  website?: string;
  operating_hours?: string;
  latitude?: number;
  longitude?: number;
  created_at: string;
  updated_at: string;
}

export interface AuthoritySearchResponse {
  authorities: Authority[];
  total: number;
  limit: number;
  offset: number;
}

export interface VoiceUploadResponse {
  transcript: string;
  response: {
    content?: string;
    message?: string;
    [key: string]: unknown;
  } | null;
  language: string;
}

export interface ApiError {
  error: string;
  message: string;
  details?: Record<string, unknown>;
}