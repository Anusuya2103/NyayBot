import React from 'react';
import { motion } from 'framer-motion';
import { Bot, User, Sparkles, AlertCircle, Scale } from 'lucide-react';
import type { ChatMessage as ChatMessageType } from '../../types';

interface ChatMessageProps {
  message: ChatMessageType;
  index: number;
}

export const ChatMessage: React.FC<ChatMessageProps> = ({ message, index }) => {
  const isUser = message.role === 'user';
  const isAssistant = message.role === 'assistant';

  return (
    <motion.div
      initial={{ opacity: 0, y: 20, scale: 0.95 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ delay: index * 0.05, duration: 0.3, ease: 'easeOut' }}
      className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}
    >
      <div className={`flex items-start space-x-3 max-w-[80%] ${isUser ? 'flex-row-reverse space-x-reverse' : ''}`}>
        {/* Avatar */}
        <div className={`flex-shrink-0 w-8 h-8 rounded-xl flex items-center justify-center ${
          isUser 
            ? 'bg-gradient-to-br from-primary-500 to-primary-600 shadow-md shadow-primary-500/20' 
            : 'bg-gradient-to-br from-gray-600 to-gray-700 shadow-md'
        }`}>
          {isUser ? (
            <User className="w-4 h-4 text-white" />
          ) : (
            <Bot className="w-4 h-4 text-white" />
          )}
        </div>

        {/* Message Bubble */}
        <div>
          <div className={`px-4 py-3 ${
            isUser
              ? 'bg-gradient-to-br from-primary-500 to-primary-600 text-white rounded-2xl rounded-tr-sm shadow-lg shadow-primary-500/20'
              : 'bg-white text-gray-800 rounded-2xl rounded-tl-sm shadow-lg shadow-gray-200/50 border border-gray-100'
          }`}>
            {isAssistant && (
              <div className="flex items-center space-x-2 text-xs text-gray-400 mb-2 pb-2 border-b border-gray-100">
                <Sparkles className="w-3 h-3 text-primary-500" />
                <span className="font-medium">NyayBot Assistant</span>
              </div>
            )}
            <div className="whitespace-pre-wrap text-sm leading-relaxed">
              {message.content}
            </div>
            {message.citations && message.citations.length > 0 && (
              <div className="mt-3 pt-3 border-t border-gray-200/50">
                <div className="flex items-center space-x-1.5 text-xs font-medium text-gray-500 mb-2">
                  <AlertCircle className="w-3 h-3" />
                  <span>Legal Sources:</span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {message.citations.map((citation, idx) => (
                    <span
                      key={idx}
                      className="inline-flex items-center px-2 py-1 bg-primary-50 text-primary-700 text-xs rounded-md border border-primary-100"
                    >
                      <Scale className="w-2.5 h-2.5 mr-1" />
                      {citation.source || citation.act}
                      {citation.section && `, §${citation.section}`}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
          <p className={`text-xs text-gray-400 mt-1 ${isUser ? 'text-right' : 'text-left'}`}>
            {new Date(message.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          </p>
        </div>
      </div>
    </motion.div>
  );
};