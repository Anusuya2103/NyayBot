import React from 'react';
import { motion } from 'framer-motion';
import { History as HistoryIcon, Trash2, Download, Search } from 'lucide-react';
import { useAuthStore } from '../store/authStore';

export const History: React.FC = () => {
  const { isAuthenticated } = useAuthStore();

  // Placeholder data - would be fetched from API in production
  const chatHistory = [
    {
      id: '1',
      title: 'Consumer Rights Query',
      date: '2024-01-15',
      preview: 'What are my rights as a consumer when...',
    },
    {
      id: '2',
      title: 'RTI Application Help',
      date: '2024-01-14',
      preview: 'How to file an RTI application for...',
    },
    {
      id: '3',
      title: 'Property Dispute',
      date: '2024-01-13',
      preview: 'Legal options for property boundary...',
    },
  ];

  if (!isAuthenticated) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="text-center">
          <HistoryIcon className="w-16 h-16 text-gray-300 mx-auto mb-4" />
          <h2 className="text-2xl font-bold text-gray-700 mb-2">Please Log In</h2>
          <p className="text-gray-500">You need to be logged in to view your chat history.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex items-center justify-between"
      >
        <div>
          <h1 className="text-3xl md:text-4xl font-bold text-legal-dark font-serif mb-2">
            Chat History
          </h1>
          <p className="text-gray-600">View and manage your previous conversations</p>
        </div>
        <div className="flex items-center space-x-3">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
            <input
              type="text"
              placeholder="Search history..."
              className="pl-10 pr-4 py-2 bg-white border border-gray-200 rounded-xl focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none"
            />
          </div>
          <button className="p-2 bg-white border border-gray-200 rounded-xl hover:bg-gray-50 transition-colors">
            <Trash2 className="w-5 h-5 text-gray-600" />
          </button>
        </div>
      </motion.div>

      {/* History List */}
      <div className="space-y-3">
        {chatHistory.map((chat, index) => (
          <motion.div
            key={chat.id}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.1 }}
            className="bg-white rounded-2xl p-6 border border-gray-100 shadow-sm hover:shadow-lg hover:border-primary-200 transition-all duration-300 cursor-pointer group"
          >
            <div className="flex items-start justify-between">
              <div className="flex-1">
                <div className="flex items-center space-x-3 mb-2">
                  <HistoryIcon className="w-5 h-5 text-primary-600" />
                  <h3 className="text-lg font-semibold text-legal-dark group-hover:text-primary-600 transition-colors">
                    {chat.title}
                  </h3>
                </div>
                <p className="text-gray-600 text-sm mb-2 line-clamp-1">{chat.preview}</p>
                <p className="text-xs text-gray-400">{chat.date}</p>
              </div>
              <button className="p-2 opacity-0 group-hover:opacity-100 transition-opacity">
                <Download className="w-5 h-5 text-gray-600" />
              </button>
            </div>
          </motion.div>
        ))}
      </div>

      {/* Empty State */}
      {chatHistory.length === 0 && (
        <motion.div
          initial={{ opacity: 0, scale: 0.95 }}
          animate={{ opacity: 1, scale: 1 }}
          className="text-center py-16"
        >
          <HistoryIcon className="w-20 h-20 text-gray-300 mx-auto mb-4" />
          <h3 className="text-xl font-semibold text-gray-700 mb-2">No Chat History Yet</h3>
          <p className="text-gray-500 mb-6">Start a conversation to see your history here</p>
        </motion.div>
      )}
    </div>
  );
};