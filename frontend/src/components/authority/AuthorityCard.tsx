import React from 'react';
import { motion } from 'framer-motion';
import { MapPin, Phone, Mail, Globe, Clock, Building2, ChevronRight } from 'lucide-react';

interface Authority {
  id: string;
  name: string;
  type: string;
  department?: string;
  state: string;
  district: string;
  city?: string;
  address?: string;
  phone?: string;
  email?: string;
  website?: string;
  operating_hours?: string;
}

interface AuthorityCardProps {
  authority: Authority;
  index: number;
}

const typeBadgeClasses: Record<string, string> = {
  court: 'bg-indigo-100 text-indigo-700 border-indigo-200',
  police: 'bg-amber-100 text-amber-700 border-amber-200',
  consumer: 'bg-emerald-100 text-emerald-700 border-emerald-200',
  labour: 'bg-cyan-100 text-cyan-700 border-cyan-200',
  rti: 'bg-violet-100 text-violet-700 border-violet-200',
  municipal: 'bg-teal-100 text-teal-700 border-teal-200',
};

export const AuthorityCard: React.FC<AuthorityCardProps> = ({ authority, index }) => {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.05, duration: 0.4 }}
      className="group bg-white rounded-2xl border border-gray-100 p-6 hover:shadow-xl hover:border-primary-200 transition-all duration-300 hover:-translate-y-1"
    >
      <div className="flex items-start justify-between mb-4">
        <div className="flex-1 min-w-0">
          <div className="flex items-center space-x-2 mb-1">
            <div className="p-1.5 rounded-lg bg-primary-50 text-primary-500 group-hover:bg-primary-100 transition-colors">
              <Building2 className="w-4 h-4" />
            </div>
            <h3 className="font-semibold text-lg text-legal-dark truncate">{authority.name}</h3>
          </div>
          {authority.department && (
            <p className="text-sm text-gray-500 ml-9">{authority.department}</p>
          )}
        </div>
        <span className={`px-3 py-1 rounded-full text-xs font-medium border ml-2 flex-shrink-0 ${
          typeBadgeClasses[authority.type] || 'bg-gray-100 text-gray-700 border-gray-200'
        }`}>
          {authority.type.charAt(0).toUpperCase() + authority.type.slice(1)}
        </span>
      </div>

      <div className="space-y-2.5 text-sm">
        {authority.address && (
          <div className="flex items-start space-x-2.5 text-gray-600">
            <MapPin className="w-4 h-4 mt-0.5 flex-shrink-0 text-gray-400 group-hover:text-primary-500 transition-colors" />
            <span className="leading-relaxed">{authority.address}</span>
          </div>
        )}
        
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-gray-500">
          {authority.phone && (
            <a href={`tel:${authority.phone}`} className="flex items-center space-x-1.5 hover:text-primary-600 transition-colors group/phone">
              <Phone className="w-4 h-4 text-gray-400 group-hover/phone:text-primary-500" />
              <span>{authority.phone}</span>
            </a>
          )}
          {authority.email && (
            <a href={`mailto:${authority.email}`} className="flex items-center space-x-1.5 hover:text-primary-600 transition-colors group/mail">
              <Mail className="w-4 h-4 text-gray-400 group-hover/mail:text-primary-500" />
              <span className="truncate max-w-[150px]">{authority.email}</span>
            </a>
          )}
        </div>

        {authority.operating_hours && (
          <div className="flex items-center space-x-2.5 text-gray-500">
            <Clock className="w-4 h-4 text-gray-400 group-hover:text-primary-500 transition-colors" />
            <span>{authority.operating_hours}</span>
          </div>
        )}

        {authority.website && (
          <a
            href={authority.website}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center space-x-1.5 text-primary-600 hover:text-primary-700 transition-colors group/website"
          >
            <Globe className="w-4 h-4" />
            <span className="truncate max-w-[200px]">{authority.website}</span>
            <ChevronRight className="w-3 h-3 opacity-0 -ml-2 group-hover/website:opacity-100 group-hover/website:ml-1 transition-all" />
          </a>
        )}
      </div>

      {/* Hover gradient overlay */}
      <div className="absolute inset-0 bg-gradient-to-br from-primary-50/30 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300 rounded-2xl pointer-events-none" />
    </motion.div>
  );
};