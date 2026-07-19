import { useState, useCallback } from 'react';
import { chatApi } from '../api/client';
import { ChatMessage, ChatSession } from '../types';

export const useChat = (initialSessionId?: string) => {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sessionId, setSessionId] = useState<string | undefined>(initialSessionId);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const sendMessage = useCallback(async (content: string, language: string = 'en') => {
    if (!content.trim()) return;

    const userMessage: ChatMessage = {
      id: Date.now().toString(),
      role: 'user',
      content,
      created_at: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setIsLoading(true);
    setError(null);

    try {
      const response = await chatApi.sendMessage({
        message: content,
        language,
        session_id: sessionId,
      });

      const data = response.data;
      
      if (!sessionId && data.session_id) {
        setSessionId(data.session_id);
      }

      const assistantMessage: ChatMessage = {
        id: data.id,
        role: 'assistant',
        content: data.content,
        citations: data.citations || [],
        created_at: data.created_at,
        session_id: data.session_id,
      };

      setMessages((prev) => [...prev, assistantMessage]);
    } catch (err: unknown) {
      const message = err instanceof Error
        ? err.message
        : (err as { response?: { data?: { message?: string } } })?.response?.data?.message || 'Failed to send message';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [sessionId]);

  const loadSession = useCallback(async (id: string) => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await chatApi.getSession(id);
      const session = response.data;
      setMessages(session.messages || []);
      setSessionId(id);
    } catch (err: unknown) {
      const message = err instanceof Error
        ? err.message
        : (err as { response?: { data?: { message?: string } } })?.response?.data?.message || 'Failed to load session';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const clearMessages = useCallback(() => {
    setMessages([]);
    setSessionId(undefined);
  }, []);

  return {
    messages,
    sessionId,
    isLoading,
    error,
    sendMessage,
    loadSession,
    clearMessages,
  };
};