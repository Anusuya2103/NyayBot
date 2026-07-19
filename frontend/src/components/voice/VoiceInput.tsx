import React, { useState, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Mic, StopCircle, Loader2, Volume2, Play, Square, Sparkles, Scale, ArrowRight } from 'lucide-react';
import { voiceApi } from '../../api/client';
import toast from 'react-hot-toast';

export const VoiceInput: React.FC = () => {
  const [isRecording, setIsRecording] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [transcript, setTranscript] = useState('');
  const [response, setResponse] = useState<string | null>(null);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;
      audioChunksRef.current = [];

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = async () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/webm' });
        await processAudio(audioBlob);
        stream.getTracks().forEach(track => track.stop());
      };

      mediaRecorder.start();
      setIsRecording(true);
      toast.success('Recording started...');
    } catch (error) {
      console.error('Error accessing microphone:', error);
      toast.error('Microphone access denied. Please allow microphone permissions.');
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
    }
  };

  const processAudio = async (audioBlob: Blob) => {
    setIsProcessing(true);
    try {
      const file = new File([audioBlob], 'recording.webm', { type: 'audio/webm' });
      const response = await voiceApi.uploadVoice(file, 'en');
      const data = response.data;
      setTranscript(data.transcript);
      setResponse(data.response?.content || data.response?.message || 'Voice processed successfully.');
      toast.success('Voice processed successfully!');
    } catch (error) {
      console.error('Error processing voice:', error);
      toast.error('Failed to process voice input. Please try again.');
    } finally {
      setIsProcessing(false);
    }
  };

  const togglePlayback = () => {
    if (audioRef.current) {
      if (isPlaying) {
        audioRef.current.pause();
        setIsPlaying(false);
      } else {
        audioRef.current.play();
        setIsPlaying(true);
      }
    }
  };

  const clearResults = () => {
    setTranscript('');
    setResponse(null);
    setAudioUrl(null);
  };

  return (
    <div className="max-w-2xl mx-auto space-y-8">
      {/* Header */}
      <div className="text-center">
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          className="inline-flex items-center space-x-2 text-sm font-medium text-primary-600 bg-primary-50/80 px-4 py-1.5 rounded-full mb-4"
        >
          <Volume2 className="w-4 h-4" />
          <span>Voice Input</span>
        </motion.div>
        <h1 className="text-3xl md:text-4xl font-bold text-legal-dark font-serif">Voice-Powered Legal Assistance</h1>
        <p className="text-gray-500 mt-2 max-w-lg mx-auto">
          Speak your legal questions naturally. Our AI will transcribe and respond instantly.
        </p>
      </div>

      {/* Voice Recorder */}
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ delay: 0.1 }}
        className="bg-white/90 backdrop-blur-sm rounded-3xl border border-gray-100 shadow-soft p-8 md:p-12 text-center"
      >
        <div className="flex flex-col items-center space-y-6">
          {/* Recording Circle */}
          <motion.div
            animate={isRecording ? {
              scale: [1, 1.05, 1],
              transition: { duration: 1.5, repeat: Infinity }
            } : {}}
            className={`w-32 h-32 rounded-full flex items-center justify-center cursor-pointer transition-all duration-300 ${
              isRecording
                ? 'bg-gradient-to-br from-red-500 to-rose-600 shadow-xl shadow-red-500/30'
                : isProcessing
                ? 'bg-gradient-to-br from-primary-500 to-primary-600 shadow-xl shadow-primary-500/30'
                : 'bg-gradient-to-br from-primary-100 to-primary-200 hover:from-primary-200 hover:to-primary-300 shadow-lg hover:shadow-xl'
            }`}
            onClick={isRecording ? stopRecording : startRecording}
          >
            <motion.div
              animate={isRecording ? { rotate: 360 } : {}}
              transition={{ duration: 3, repeat: Infinity, ease: 'linear' }}
            >
              {isRecording ? (
                <StopCircle className="w-14 h-14 text-white" />
              ) : isProcessing ? (
                <Loader2 className="w-14 h-14 text-white animate-spin" />
              ) : (
                <Mic className="w-14 h-14 text-primary-500" />
              )}
            </motion.div>
          </motion.div>

          <div className="space-y-2">
            <p className="text-lg font-semibold text-legal-dark">
              {isRecording ? 'Recording...' : isProcessing ? 'Processing...' : 'Tap to Speak'}
            </p>
            <p className="text-sm text-gray-500">
              {isRecording
                ? 'Tap the circle again to stop recording'
                : isProcessing
                ? 'Your voice is being processed'
                : 'Click the microphone to start speaking'}
            </p>
          </div>

          {/* Waveform Animation */}
          {isRecording && (
            <div className="flex items-center justify-center space-x-1">
              {[1, 2, 3, 4, 5].map((i) => (
                <motion.div
                  key={i}
                  animate={{
                    height: [8, 24, 8],
                    transition: { duration: 0.5, repeat: Infinity, delay: i * 0.1 }
                  }}
                  className="w-1.5 bg-red-500 rounded-full"
                />
              ))}
            </div>
          )}
        </div>
      </motion.div>

      {/* Results */}
      <AnimatePresence>
        {(transcript || response) && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            className="space-y-4"
          >
            {/* Transcript */}
            {transcript && (
              <div className="bg-white/90 backdrop-blur-sm rounded-2xl border border-gray-100 shadow-soft p-6">
                <div className="flex items-center space-x-2 mb-3">
                  <Mic className="w-4 h-4 text-primary-500" />
                  <h3 className="text-sm font-semibold text-gray-700">Your Voice Input</h3>
                </div>
                <p className="text-gray-600 leading-relaxed">{transcript}</p>
              </div>
            )}

            {/* Response */}
            {response && (
              <div className="bg-gradient-to-br from-primary-50 to-primary-100/50 rounded-2xl border border-primary-100 shadow-soft p-6">
                <div className="flex items-center space-x-2 mb-3">
                  <Sparkles className="w-4 h-4 text-primary-500" />
                  <h3 className="text-sm font-semibold text-primary-700">AI Response</h3>
                </div>
                <p className="text-gray-700 leading-relaxed">{response}</p>
              </div>
            )}

            {/* Actions */}
            <div className="flex items-center justify-center space-x-4">
              {audioUrl && (
                <button
                  onClick={togglePlayback}
                  className="btn-secondary inline-flex items-center space-x-2"
                >
                  {isPlaying ? <Square className="w-4 h-4" /> : <Play className="w-4 h-4" />}
                  <span>{isPlaying ? 'Stop' : 'Playback'}</span>
                </button>
              )}
              <button
                onClick={clearResults}
                className="btn-ghost text-sm"
              >
                Clear Results
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Tips */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.3 }}
        className="bg-white/50 backdrop-blur-sm rounded-2xl border border-gray-100 p-6"
      >
        <h3 className="text-sm font-semibold text-gray-700 mb-3 flex items-center space-x-2">
          <Sparkles className="w-4 h-4 text-amber-500" />
          <span>Tips for best results</span>
        </h3>
        <ul className="space-y-2 text-sm text-gray-500">
          <li className="flex items-start space-x-2">
            <ArrowRight className="w-3.5 h-3.5 mt-0.5 text-primary-400 flex-shrink-0" />
            <span>Speak clearly and at a moderate pace</span>
          </li>
          <li className="flex items-start space-x-2">
            <ArrowRight className="w-3.5 h-3.5 mt-0.5 text-primary-400 flex-shrink-0" />
            <span>Keep your questions concise and specific</span>
          </li>
          <li className="flex items-start space-x-2">
            <ArrowRight className="w-3.5 h-3.5 mt-0.5 text-primary-400 flex-shrink-0" />
            <span>Ensure you're in a quiet environment</span>
          </li>
          <li className="flex items-start space-x-2">
            <ArrowRight className="w-3.5 h-3.5 mt-0.5 text-primary-400 flex-shrink-0" />
            <span>Supported languages: English, Hindi, and regional Indian languages</span>
          </li>
        </ul>
      </motion.div>
    </div>
  );
};