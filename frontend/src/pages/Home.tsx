import React from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { 
  MessageSquare, Building2, FileText, Mic, Scale, 
  Shield, Clock, Users, Award, ChevronRight, Sparkles,
  ArrowRight, CheckCircle, BookOpen, Gavel
} from 'lucide-react';
import { useAuthStore } from '../store/authStore';

const fadeInUp = {
  initial: { opacity: 0, y: 30 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.6, ease: 'easeOut' }
};

const fadeInLeft = {
  initial: { opacity: 0, x: -30 },
  animate: { opacity: 1, x: 0 },
  transition: { duration: 0.6, ease: 'easeOut' }
};

const fadeInRight = {
  initial: { opacity: 0, x: 30 },
  animate: { opacity: 1, x: 0 },
  transition: { duration: 0.6, ease: 'easeOut' }
};

const staggerContainer = {
  animate: {
    transition: {
      staggerChildren: 0.1,
      delayChildren: 0.2,
    }
  }
};

const scaleIn = {
  initial: { opacity: 0, scale: 0.8 },
  animate: { opacity: 1, scale: 1 },
  transition: { duration: 0.5, ease: 'easeOut' }
};

export const Home: React.FC = () => {
  const navigate = useNavigate();
  const { isAuthenticated } = useAuthStore();

  const features = [
    {
      icon: MessageSquare,
      title: 'Legal Chat Assistant',
      description: 'Get instant answers about Indian laws, procedures, and your legal rights with AI-powered conversations.',
      action: () => navigate('/chat'),
      gradient: 'from-blue-500 to-indigo-600',
      shadowColor: 'shadow-blue-500/25',
      iconBg: 'bg-blue-100',
      iconColor: 'text-blue-600',
    },
    {
      icon: Building2,
      title: 'Find Authorities',
      description: 'Locate government offices, courts, police stations, and legal departments near your location.',
      action: () => navigate('/authorities'),
      gradient: 'from-emerald-500 to-teal-600',
      shadowColor: 'shadow-emerald-500/25',
      iconBg: 'bg-emerald-100',
      iconColor: 'text-emerald-600',
    },
    {
      icon: FileText,
      title: 'Draft Complaints',
      description: 'Generate professional legal complaints, RTI applications, and legal notices with guided assistance.',
      action: () => navigate('/chat'),
      gradient: 'from-purple-500 to-pink-600',
      shadowColor: 'shadow-purple-500/25',
      iconBg: 'bg-purple-100',
      iconColor: 'text-purple-600',
    },
    {
      icon: Mic,
      title: 'Voice Input',
      description: 'Speak your legal questions naturally for hands-free assistance with multi-language support.',
      action: () => navigate('/voice'),
      gradient: 'from-orange-500 to-red-600',
      shadowColor: 'shadow-orange-500/25',
      iconBg: 'bg-orange-100',
      iconColor: 'text-orange-600',
    },
  ];

  const stats = [
    { icon: Scale, value: '10+', label: 'Legal Areas', gradient: 'from-primary-500 to-primary-600' },
    { icon: Users, value: '2K+', label: 'Users Helped', gradient: 'from-emerald-500 to-teal-600' },
    { icon: Clock, value: '24/7', label: 'Available', gradient: 'from-amber-500 to-orange-600' },
    { icon: Award, value: '99%', label: 'Accuracy', gradient: 'from-purple-500 to-pink-600' },
  ];

  const legalAreas = [
    { name: 'Consumer Rights', icon: Shield },
    { name: 'RTI Act', icon: FileText },
    { name: 'Labour Laws', icon: Users },
    { name: 'Domestic Violence', icon: Shield },
    { name: 'FIR Filing', icon: Gavel },
    { name: 'Property Law', icon: BookOpen },
    { name: 'Contract Law', icon: FileText },
    { name: 'Criminal Law', icon: Gavel },
    { name: 'Family Law', icon: Users },
    { name: 'Constitutional Rights', icon: Scale },
  ];

  const testimonials = [
    {
      quote: "NyayBot helped me understand my consumer rights and file a complaint against a fraudulent company. The process was incredibly smooth.",
      author: "Priya S.",
      role: "Consumer Rights Case",
      rating: 5,
    },
    {
      quote: "I was able to draft an RTI application in minutes. The AI guidance made it so simple even without legal background.",
      author: "Rahul M.",
      role: "RTI Application",
      rating: 5,
    },
  ];

  return (
    <div className="space-y-20 md:space-y-28">
      {/* Hero Section */}
      <motion.div 
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.8 }}
        className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-primary-600 via-primary-700 to-secondary-700 text-white"
      >
        {/* Animated Background Patterns */}
        <div className="absolute inset-0 overflow-hidden">
          <div className="absolute -top-40 -right-40 w-80 h-80 bg-white/10 rounded-full blur-3xl animate-blob" />
          <div className="absolute -bottom-40 -left-40 w-96 h-96 bg-secondary-500/20 rounded-full blur-3xl animate-blob animation-delay-2000" />
          <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-primary-500/10 rounded-full blur-3xl" />
          <div className="absolute inset-0 bg-grid-pattern opacity-[0.03]" />
        </div>

        <div className="relative p-8 md:p-16 lg:p-20">
          <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-10">
            <div className="space-y-6 max-w-2xl">
              <motion.div
                initial={{ scale: 0, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                transition={{ type: 'spring', stiffness: 200, damping: 15, delay: 0.2 }}
                className="inline-flex items-center space-x-2 bg-white/15 backdrop-blur-md px-4 py-2 rounded-full text-sm border border-white/10"
              >
                <Sparkles className="w-4 h-4 text-amber-300" />
                <span>⚖️ Free AI-Powered Legal Assistance</span>
              </motion.div>
              
              <motion.h1 
                variants={fadeInUp}
                initial="initial"
                animate="animate"
                className="text-4xl md:text-5xl lg:text-7xl font-bold font-serif leading-tight"
              >
                Your AI-Powered
                <span className="block text-transparent bg-clip-text bg-gradient-to-r from-amber-200 via-yellow-300 to-amber-100 animate-gradient">
                  Legal Companion
                </span>
              </motion.h1>
              
              <motion.p 
                variants={fadeInUp}
                initial="initial"
                animate="animate"
                className="text-lg md:text-xl text-primary-100/90 max-w-xl leading-relaxed"
              >
                Understand Indian laws, draft legal complaints, and find government authorities instantly with the power of advanced AI technology.
              </motion.p>

              <motion.div 
                variants={fadeInUp}
                initial="initial"
                animate="animate"
                className="flex flex-wrap gap-4 pt-4"
              >
                {!isAuthenticated ? (
                  <>
                    <motion.button 
                      whileHover={{ scale: 1.05 }}
                      whileTap={{ scale: 0.95 }}
                      onClick={() => navigate('/register')}
                      className="group px-8 py-3.5 bg-white text-primary-600 font-semibold rounded-xl hover:shadow-2xl transition-all duration-300 flex items-center space-x-2"
                    >
                      <span>Get Started Free</span>
                      <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
                    </motion.button>
                    <motion.button 
                      whileHover={{ scale: 1.05 }}
                      whileTap={{ scale: 0.95 }}
                      onClick={() => navigate('/login')}
                      className="px-8 py-3.5 bg-white/10 backdrop-blur-sm text-white font-medium rounded-xl hover:bg-white/20 transition-all duration-300 border border-white/20"
                    >
                      Sign In
                    </motion.button>
                  </>
                ) : (
                  <motion.button 
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    onClick={() => navigate('/chat')}
                    className="group px-8 py-3.5 bg-white text-primary-600 font-semibold rounded-xl hover:shadow-2xl transition-all duration-300 flex items-center space-x-2"
                  >
                    <MessageSquare className="w-5 h-5" />
                    <span>Start Chatting</span>
                    <ChevronRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
                  </motion.button>
                )}
              </motion.div>
            </div>

            <motion.div
              variants={scaleIn}
              initial="initial"
              animate="animate"
              className="hidden lg:block flex-shrink-0"
            >
              <div className="relative">
                <div className="w-56 h-56 bg-gradient-to-br from-amber-400 via-yellow-500 to-amber-600 rounded-3xl rotate-12 shadow-2xl flex items-center justify-center animate-float">
                  <Scale className="w-28 h-28 text-white/90" />
                </div>
                <div className="absolute -top-4 -right-4 w-16 h-16 bg-white/20 backdrop-blur-md rounded-2xl flex items-center justify-center border border-white/20">
                  <Sparkles className="w-8 h-8 text-amber-300" />
                </div>
              </div>
            </motion.div>
          </div>

          {/* Stats */}
          <motion.div 
            variants={staggerContainer}
            initial="initial"
            animate="animate"
            className="grid grid-cols-2 md:grid-cols-4 gap-4 md:gap-6 mt-12 pt-8 border-t border-white/15"
          >
            {stats.map((stat, index) => {
              const Icon = stat.icon;
              return (
                <motion.div
                  key={index}
                  variants={fadeInUp}
                  className="flex items-center space-x-3 group"
                >
                  <div className={`w-12 h-12 bg-gradient-to-br ${stat.gradient} rounded-xl flex items-center justify-center shadow-lg group-hover:scale-110 transition-transform duration-300`}>
                    <Icon className="w-6 h-6 text-white" />
                  </div>
                  <div>
                    <div className="text-2xl md:text-3xl font-bold">{stat.value}</div>
                    <div className="text-sm text-primary-200">{stat.label}</div>
                  </div>
                </motion.div>
              );
            })}
          </motion.div>
        </div>
      </motion.div>

      {/* Features Grid */}
      <div>
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
          viewport={{ once: true, margin: '-100px' }}
          className="text-center mb-12"
        >
          <span className="inline-flex items-center space-x-2 text-sm font-medium text-primary-600 bg-primary-50 px-4 py-1.5 rounded-full mb-4">
            <Sparkles className="w-4 h-4" />
            <span>Features</span>
          </span>
          <h2 className="section-title">How Can We Help You?</h2>
          <p className="section-subtitle max-w-2xl mx-auto">Choose a feature to get started with your legal journey</p>
        </motion.div>

        <motion.div 
          variants={staggerContainer}
          initial="initial"
          whileInView="animate"
          viewport={{ once: true, margin: '-50px' }}
          className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6"
        >
          {features.map((feature, index) => {
            const Icon = feature.icon;
            return (
              <motion.div
                key={index}
                variants={fadeInUp}
                whileHover={{ y: -8, transition: { duration: 0.2 } }}
                onClick={feature.action}
                className="group cursor-pointer"
              >
                <div className="card p-6 h-full hover:border-primary-200 hover-card relative overflow-hidden">
                  {/* Gradient overlay on hover */}
                  <div className="absolute inset-0 bg-gradient-to-br from-primary-50/50 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
                  
                  <div className="relative">
                    <div className={`w-14 h-14 rounded-2xl bg-gradient-to-br ${feature.gradient} flex items-center justify-center mb-4 group-hover:scale-110 transition-transform duration-300 shadow-lg ${feature.shadowColor}`}>
                      <Icon className="w-7 h-7 text-white" />
                    </div>
                    <h3 className="text-lg font-semibold text-legal-dark mb-2">{feature.title}</h3>
                    <p className="text-sm text-gray-500 leading-relaxed">{feature.description}</p>
                    <div className="mt-4 flex items-center text-sm font-medium text-primary-600 group-hover:translate-x-2 transition-transform duration-300">
                      Learn More <ChevronRight className="w-4 h-4 ml-1" />
                    </div>
                  </div>
                </div>
              </motion.div>
            );
          })}
        </motion.div>
      </div>

      {/* Legal Areas */}
      <motion.div
        initial={{ opacity: 0, y: 30 }}
        whileInView={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6 }}
        viewport={{ once: true, margin: '-100px' }}
        className="relative"
      >
        <div className="absolute inset-0 bg-gradient-to-r from-primary-50/50 via-white to-secondary-50/30 rounded-3xl" />
        <div className="relative bg-white/80 backdrop-blur-sm rounded-3xl p-8 md:p-10 border border-gray-100/80 shadow-soft">
          <div className="flex flex-col md:flex-row md:items-center justify-between mb-8">
            <div>
              <span className="inline-flex items-center space-x-2 text-sm font-medium text-emerald-600 bg-emerald-50 px-4 py-1.5 rounded-full mb-3">
                <BookOpen className="w-4 h-4" />
                <span>Legal Coverage</span>
              </span>
              <h3 className="text-2xl md:text-3xl font-semibold text-legal-dark font-serif">Areas of Law Covered</h3>
            </div>
            <p className="text-gray-500 text-sm mt-2 md:mt-0">Comprehensive coverage of Indian legal domains</p>
          </div>
          
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-3">
            {legalAreas.map((area) => {
              const Icon = area.icon;
              return (
                <motion.div
                  key={area.name}
                  whileHover={{ scale: 1.05, y: -2 }}
                  className="group px-4 py-3 bg-gradient-to-br from-gray-50 to-primary-50/50 rounded-xl text-sm text-gray-700 font-medium border border-gray-100 hover:border-primary-200 hover:text-primary-700 transition-all duration-200 cursor-default text-center"
                >
                  <Icon className="w-4 h-4 mx-auto mb-1 text-gray-400 group-hover:text-primary-500 transition-colors" />
                  {area.name}
                </motion.div>
              );
            })}
          </div>
        </div>
      </motion.div>

      {/* Testimonials */}
      <motion.div
        initial={{ opacity: 0, y: 30 }}
        whileInView={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6 }}
        viewport={{ once: true, margin: '-100px' }}
      >
        <div className="text-center mb-10">
          <span className="inline-flex items-center space-x-2 text-sm font-medium text-amber-600 bg-amber-50 px-4 py-1.5 rounded-full mb-4">
            <Users className="w-4 h-4" />
            <span>Testimonials</span>
          </span>
          <h2 className="section-title">What Our Users Say</h2>
          <p className="section-subtitle">Real experiences from people who used NyayBot</p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {testimonials.map((testimonial, index) => (
            <motion.div
              key={index}
              variants={fadeInUp}
              initial="initial"
              whileInView="animate"
              viewport={{ once: true }}
              className="bg-white rounded-2xl p-6 border border-gray-100 shadow-soft hover:shadow-lg transition-all duration-300"
            >
              <div className="flex items-center space-x-1 mb-4">
                {[...Array(testimonial.rating)].map((_, i) => (
                  <svg key={i} className="w-5 h-5 text-amber-400 fill-current" viewBox="0 0 20 20">
                    <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" />
                  </svg>
                ))}
              </div>
              <p className="text-gray-600 leading-relaxed mb-4">"{testimonial.quote}"</p>
              <div className="flex items-center space-x-3">
                <div className="w-10 h-10 bg-gradient-to-br from-primary-500 to-secondary-500 rounded-full flex items-center justify-center text-white text-sm font-medium">
                  {testimonial.author.charAt(0)}
                </div>
                <div>
                  <p className="text-sm font-medium text-legal-dark">{testimonial.author}</p>
                  <p className="text-xs text-gray-500">{testimonial.role}</p>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      </motion.div>

      {/* CTA */}
      {!isAuthenticated && (
        <motion.div
          initial={{ opacity: 0, scale: 0.95 }}
          whileInView={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.6 }}
          viewport={{ once: true }}
          className="relative overflow-hidden rounded-3xl bg-gradient-to-r from-primary-600 via-primary-700 to-secondary-600 p-8 md:p-12 text-center text-white"
        >
          <div className="absolute inset-0 opacity-10">
            <div className="absolute top-0 right-0 w-64 h-64 bg-white rounded-full blur-3xl" />
            <div className="absolute bottom-0 left-0 w-96 h-96 bg-secondary-500 rounded-full blur-3xl" />
          </div>
          
          <div className="relative">
            <motion.div
              initial={{ scale: 0 }}
              whileInView={{ scale: 1 }}
              transition={{ type: 'spring', stiffness: 200, damping: 10 }}
              className="w-16 h-16 bg-white/20 backdrop-blur-sm rounded-2xl flex items-center justify-center mx-auto mb-6"
            >
              <Scale className="w-8 h-8 text-white" />
            </motion.div>
            
            <h3 className="text-3xl md:text-4xl font-bold font-serif mb-4">Ready to Get Legal Help?</h3>
            <p className="text-primary-100/90 mb-8 max-w-2xl mx-auto text-lg">
              Join thousands of users who are using NyayBot to understand their legal rights and take action. 
              Start your legal journey today.
            </p>
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={() => navigate('/register')}
              className="group px-8 py-3.5 bg-white text-primary-600 font-semibold rounded-xl hover:shadow-2xl transition-all duration-300 inline-flex items-center space-x-2"
            >
              <span>Create Free Account</span>
              <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
            </motion.button>
          </div>
        </motion.div>
      )}
    </div>
  );
};