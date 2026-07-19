import React, { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Scale, Sparkles, ChevronRight } from 'lucide-react';
import { ChatMessage } from './ChatMessage';
import { MessageInput } from './MessageInput';
import { useChat } from '../../hooks/useChat';

export const ChatInterface: React.FC = () => {
  const { messages, isLoading, sendMessage, clearMessages } = useChat();
  const [input, setInput] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const recognitionRef = useRef<any>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const suggestedQuestions = [
    "How do I file a consumer complaint?",
    "What is the RTI Act and how to use it?",
    "How to get protection from domestic violence?",
    "What are my rights as an employee?",
    "How to file an FIR in India?",
    "What is the Consumer Protection Act?"
  ];

  const handleSend = async () => {
    if (!input.trim() || isLoading) return;
    await sendMessage(input);
    setInput('');
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const startRecording = () => {
    if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) return;
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    recognitionRef.current = new SpeechRecognition();
    recognitionRef.current.continuous = false;
    recognitionRef.current.interimResults = false;
    recognitionRef.current.lang = 'en-US';
    recognitionRef.current.onstart = () => setIsRecording(true);
    recognitionRef.current.onresult = (event: any) => {
      setInput(event.results[0][0].transcript);
      setIsRecording(false);
    };
    recognitionRef.current.onerror = () => setIsRecording(false);
    recognitionRef.current.onend = () => setIsRecording(false);
    recognitionRef.current.start();
  };

  const stopRecording = () => {
    if (recognitionRef.current) {
      recognitionRef.current.stop();
      setIsRecording(false);
    }
  };

  const toggleRecording = () => {
    if (isRecording) stopRecording();
    else startRecording();
  };

  return (
    <div className="max-w-4xl mx-auto h-[calc(100vh-8rem)] flex flex-col">
      {/* Header */}
      <div className="bg-white/90 backdrop-blur-xl rounded-t-2xl border-b border-gray-100 px-6 py-4 shadow-sm">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 bg-gradient-to-br from-primary-500 to-primary-600 rounded-xl flex items-center justify-center shadow-lg shadow-primary-500/20">
              <Scale className="w-5 h-5 text-white" />
            </div>
            <div>
              <h1 className="text-lg font-semibold text-legal-dark">Legal Assistant</h1>
              <div className="flex items-center space-x-2">
                <span className="w-1.5 h-1.5 bg-green-500 rounded-full animate-pulse" />
                <p className="text-sm text-gray-500">Online</p>
              </div>
            </div>
          </div>
          {messages.length > 0 && (
            <button
              onClick={clearMessages}
              className="text-xs text-gray-400 hover:text-red-500 px-3 py-1.5 rounded-lg hover:bg-red-50 transition-colors"
            >
              Clear chat
            </button>
          )}
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto bg-gradient-to-b from-gray-50/50 to-white p-4 md:p-6 space-y-4 scrollbar-hide">
        {messages.length === 0 ? (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="flex flex-col items-center justify-center h-full text-center px-4"
          >
            <div className="relative mb-8">
              <div className="w-28 h-28 bg-gradient-to-br from-primary-100 via-primary-200 to-primary-300 rounded-3xl flex items-center justify-center shadow-lg shadow-primary-500/10">
                <Scale className="w-14 h-14 text-primary-500" />
              </div>
              <div className="absolute -top-2 -right-2 w-10 h-10 bg-amber-100 rounded-xl flex items-center justify-center border-2 border-white">
                <Sparkles className="w-5 h-5 text-amber-500" />
              </div>
            </div>
            <h2 className="text-2xl font-semibold text-legal-dark font-serif mb-2">Start a Legal Conversation</h2>
            <p className="text-gray-500 max-w-md mb-8">
              Ask about consumer rights, RTI, labour laws, or any legal procedure in India.
            </p>
            <div className="w-full max-w-2xl">
              <p className="text-xs font-medium text-gray-400 uppercase tracking-wider mb-3">
                Suggested Questions
              </p>
              <div className="flex flex-wrap justify-center gap-2">
                {suggestedQuestions.map((question) => (
                  <motion.button
                    key={question}
                    whileHover={{ scale: 1.02, y: -1 }}
                    whileTap={{ scale: 0.98 }}
                    onClick={() => setInput(question)}
                    className="px-4 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-700 hover:border-primary-300 hover:text-primary-600 hover:shadow-md transition-all duration-200 flex items-center space-x-2 group"
                  >
                    <Sparkles className="w-3.5 h-3.5 text-gray-300 group-hover:text-primary-400 transition-colors" />
                    <span>{question}</span>
                    <ChevronRight className="w-3.5 h-3.5 text-gray-300 group-hover:text-primary-400 transition-colors" />
                  </motion.button>
                ))}
              </div>
            </div>
          </motion.div>
        ) : (
          <AnimatePresence initial={false}>
            {messages.map((message, index) => (
              <ChatMessage key={message.id} message={message} index={index} />
            ))}
          </AnimatePresence>
        )}
        {isLoading && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="flex justify-start"
          >
            <div className="flex items-start space-x-3">
              <div className="w-8 h-8 bg-gradient-to-br from-gray-600 to-gray-700 rounded-xl flex items-center justify-center shadow-md">
                <Scale className="w-4 h-4 text-white" />
              </div>
              <div className="bg-white border border-gray-200 rounded-2xl rounded-tl-sm px-5 py-4 shadow-lg shadow-gray-200/50">
                <div className="flex items-center space-x-3">
                  <div className="flex space-x-1">
                    <span className="w-2 h-2 bg-primary-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                    <span className="w-2 h-2 bg-primary-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                    <span className="w-2 h-2 bg-primary-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                  </div>
                  <span className="text-sm text-gray-500 font-medium">Thinking...</span>
                </div>
              </div>
            </div>
          </motion.div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input Area */}
      <MessageInput
        input={input}
        setInput={setInput}
        handleSend={handleSend}
        handleKeyPress={handleKeyPress}
        isLoading={isLoading}
        isRecording={isRecording}
        toggleRecording={toggleRecording}
        placeholder="Type your legal question..."
      />

      {/* Disclaimer */}
      <div className="bg-white/80 backdrop-blur-sm rounded-b-2xl px-6 py-3 border-t border-gray-50">
        <p className="text-xs text-gray-400 text-center flex items-center justify-center space-x-1.5">
          <Scale className="w-3 h-3" />
          <span>NyayBot provides legal information, not legal advice. Consult a lawyer for specific cases.</span>
        </p>
      </div>
    </div>
  );
};