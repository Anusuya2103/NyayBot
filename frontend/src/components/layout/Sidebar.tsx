import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { 
  MessageSquare, 
  Building2, 
  Home, 
  Mic, 
  History,
  FileText,
  Scale,
  ChevronRight
} from 'lucide-react';
import { motion } from 'framer-motion';

interface SidebarProps {
  isAuthenticated: boolean;
}

export const Sidebar: React.FC<SidebarProps> = ({ isAuthenticated }) => {
  const location = useLocation();

  if (!isAuthenticated) return null;

  const navItems = [
    { path: '/', icon: Home, label: 'Home' },
    { path: '/chat', icon: MessageSquare, label: 'Chat Assistant', badge: 'New' },
    { path: '/authorities', icon: Building2, label: 'Authorities' },
    { path: '/voice', icon: Mic, label: 'Voice Input' },
    { path: '/history', icon: History, label: 'History' },
  ];

  const bottomItems = [
    { icon: FileText, label: 'Legal Documents' },
    { icon: Scale, label: 'Know Your Rights' },
  ];

  return (
    <aside className="fixed left-0 top-16 bottom-0 w-64 bg-white/90 backdrop-blur-xl border-r border-gray-200/80 overflow-y-auto hidden md:block z-40 shadow-sm">
      <nav className="p-4 space-y-1">
        <div className="px-3 py-2 text-xs font-semibold text-gray-400 uppercase tracking-wider flex items-center space-x-2">
          <span className="w-1 h-4 bg-primary-500 rounded-full" />
          <span>Main Menu</span>
        </div>
        
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = location.pathname === item.path;
          return (
            <Link
              key={item.path}
              to={item.path}
              className={`group relative flex items-center space-x-3 px-3 py-2.5 rounded-xl transition-all duration-200 ${
                isActive
                  ? 'bg-gradient-to-r from-primary-50 to-primary-50/50 text-primary-600 font-medium shadow-sm'
                  : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
              }`}
            >
              <div className={`p-1.5 rounded-lg transition-all duration-200 ${
                isActive 
                  ? 'bg-primary-100 text-primary-600' 
                  : 'text-gray-400 group-hover:text-primary-500 group-hover:bg-primary-50'
              }`}>
                <Icon className="w-4 h-4" />
              </div>
              <span className="text-sm">{item.label}</span>
              
              {item.badge && (
                <span className="ml-auto px-2 py-0.5 text-xs font-medium text-primary-600 bg-primary-100 rounded-full">
                  {item.badge}
                </span>
              )}
              
              {isActive && (
                <motion.div
                  layoutId="sidebar-active"
                  className="absolute right-0 w-1 h-6 bg-primary-500 rounded-full"
                />
              )}
            </Link>
          );
        })}
      </nav>

      {/* Bottom Section */}
      <div className="absolute bottom-0 left-0 right-0 p-4 border-t border-gray-100 bg-gradient-to-t from-white via-white to-transparent">
        <div className="space-y-1">
          {bottomItems.map((item, index) => {
            const Icon = item.icon;
            return (
              <button
                key={index}
                className="w-full flex items-center space-x-3 px-3 py-2.5 rounded-xl text-sm text-gray-500 hover:text-primary-600 hover:bg-primary-50 transition-all duration-200 group"
              >
                <div className="p-1.5 rounded-lg text-gray-400 group-hover:text-primary-500 group-hover:bg-primary-100 transition-all duration-200">
                  <Icon className="w-4 h-4" />
                </div>
                <span>{item.label}</span>
                <ChevronRight className="w-3.5 h-3.5 ml-auto text-gray-300 group-hover:text-primary-400 group-hover:translate-x-0.5 transition-all" />
              </button>
            );
          })}
        </div>
      </div>
    </aside>
  );
};