import React from 'react';
import { motion } from 'framer-motion';
import { MessageSquare, Clock, Trash2, ChevronRight, Search } from 'lucide-react';
import type { ChatSession } from '../../types';

interface ChatHistoryProps {
  sessions: ChatSession[];
  onSelectSession: (id: string) => void;
  onDeleteSession: (id: string) => void;
  currentSessionId?: string;
  isLoading?: boolean;
}

export const ChatHistory: React.FC<ChatHistoryProps> = ({
  sessions,
  onSelectSession,
  onDeleteSession,
  currentSessionId,
  isLoading = false,
}) => {
  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr);
    const now = new Date();
    const diff = now.getTime() - date.getTime();
    const days = Math.floor(diff / (1000 * 60 * 60 * 24));

    if (days === 0) return 'Today';
    if (days === 1) return 'Yesterday';
    if (days < 7) return `${days} days ago`;
    return date.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });
  };

  if (isLoading) {
    return (
      <div className="p-4 space-y-3">
        {[1, 2, 3].map((i) => (
          <div key={i} className="animate-pulse">
            <div className="h-4 bg-gray-200 rounded w-3/4 mb-2" />
            <div className="h-3 bg-gray-100 rounded w-1/2" />
          </div>
        ))}
      </div>
    );
  }

  if (sessions.length === 0) {
    return (
      <div className="p-8 text-center">
        <div className="w-12 h-12 bg-gray-50 rounded-2xl flex items-center justify-center mx-auto mb-3">
          <Search className="w-6 h-6 text-gray-300" />
        </div>
        <p className="text-sm text-gray-500">No chat history yet</p>
        <p className="text-xs text-gray-400 mt-1">Start a conversation to see it here</p>
      </div>
    );
  }

  return (
    <div className="space-y-1 p-2">
      <div className="px-3 py-2 text-xs font-semibold text-gray-400 uppercase tracking-wider flex items-center space-x-2">
        <Clock className="w-3 h-3" />
        <span>Recent Chats</span>
      </div>
      {sessions.map((session) => (
        <motion.div
          key={session.id}
          initial={{ opacity: 0, x: -10 }}
          animate={{ opacity: 1, x: 0 }}
          className={`group flex items-center justify-between px-3 py-2.5 rounded-xl cursor-pointer transition-all duration-200 ${
            session.id === currentSessionId
              ? 'bg-primary-50 text-primary-600'
              : 'hover:bg-gray-50 text-gray-700'
          }`}
          onClick={() => onSelectSession(session.id)}
        >
          <div className="flex items-center space-x-3 min-w-0">
            <div className={`p-1.5 rounded-lg ${
              session.id === currentSessionId ? 'bg-primary-100' : 'bg-gray-100'
            }`}>
              <MessageSquare className="w-3.5 h-3.5" />
            </div>
            <div className="min-w-0">
              <p className="text-sm font-medium truncate">{session.title || 'New Chat'}</p>
              <p className="text-xs text-gray-400">{formatDate(session.updated_at || session.created_at)}</p>
            </div>
          </div>
          <div className="flex items-center space-x-1">
            <button
              onClick={(e) => { e.stopPropagation(); onDeleteSession(session.id); }}
              className="p-1.5 rounded-lg opacity-0 group-hover:opacity-100 hover:bg-red-50 text-gray-400 hover:text-red-500 transition-all"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </button>
            <ChevronRight className={`w-4 h-4 ${
              session.id === currentSessionId ? 'text-primary-400' : 'text-gray-300'
            }`} />
          </div>
        </motion.div>
      ))}
    </div>
  );
};