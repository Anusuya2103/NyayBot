import React, { useRef, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Send, Mic, StopCircle, Loader2 } from 'lucide-react';

interface MessageInputProps {
  input: string;
  setInput: (value: string) => void;
  handleSend: () => void;
  handleKeyPress: (e: React.KeyboardEvent) => void;
  isLoading: boolean;
  isRecording: boolean;
  toggleRecording: () => void;
  placeholder?: string;
}

export const MessageInput: React.FC<MessageInputProps> = ({
  input,
  setInput,
  handleSend,
  handleKeyPress,
  isLoading,
  isRecording,
  toggleRecording,
  placeholder = 'Type your message...',
}) => {
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (inputRef.current) {
      inputRef.current.style.height = 'auto';
      inputRef.current.style.height = Math.min(inputRef.current.scrollHeight, 128) + 'px';
    }
  }, [input]);

  return (
    <div className="bg-white/90 backdrop-blur-xl rounded-b-2xl border-t border-gray-100 p-4 md:p-6 shadow-sm">
      <div className="flex items-end space-x-3">
        <motion.button
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
          onClick={toggleRecording}
          className={`p-3 rounded-xl transition-all duration-200 ${
            isRecording
              ? 'text-white bg-red-500 hover:bg-red-600 animate-pulse shadow-lg shadow-red-500/25'
              : 'text-gray-400 hover:text-primary-500 hover:bg-primary-50'
          }`}
          title={isRecording ? 'Stop recording' : 'Start voice input'}
        >
          {isRecording ? <StopCircle className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
        </motion.button>
        
        <div className="flex-1 relative">
          <textarea
            ref={inputRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder={placeholder}
            className="w-full resize-none rounded-xl border-2 border-gray-200 px-4 py-3.5 pr-4 focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none transition-all duration-200 hover:border-primary-300 text-sm min-h-[52px] max-h-32 bg-gray-50/50 focus:bg-white"
            rows={1}
            disabled={isLoading}
          />
        </div>
        
        <motion.button
          whileHover={input.trim() && !isLoading ? { scale: 1.05 } : {}}
          whileTap={input.trim() && !isLoading ? { scale: 0.95 } : {}}
          onClick={handleSend}
          disabled={!input.trim() || isLoading}
          className="p-3.5 bg-gradient-to-r from-primary-500 to-primary-600 text-white rounded-xl hover:shadow-lg hover:shadow-primary-500/25 transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed active:scale-95"
        >
          {isLoading ? (
            <Loader2 className="w-5 h-5 animate-spin" />
          ) : (
            <Send className="w-5 h-5" />
          )}
        </motion.button>
      </div>
    </div>
  );
};