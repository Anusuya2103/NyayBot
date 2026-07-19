import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { Search, MapPin, Phone, Mail, Globe, Clock, Building2, Filter, X, ChevronRight, Sparkles, Loader2 } from 'lucide-react';
import { authorityApi } from '../api/client';
import toast from 'react-hot-toast';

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

const fadeInUp = {
  initial: { opacity: 0, y: 20 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.4 }
};

const staggerContainer = {
  animate: {
    transition: {
      staggerChildren: 0.05
    }
  }
};

const authorityTypes = [
  { value: '', label: 'All Types' },
  { value: 'court', label: 'Court', color: 'badge-primary' },
  { value: 'police', label: 'Police Station', color: 'badge-gold' },
  { value: 'consumer', label: 'Consumer Forum', color: 'badge-success' },
  { value: 'labour', label: 'Labour Department', color: 'badge-warning' },
  { value: 'rti', label: 'RTI Office', color: 'badge-primary' },
  { value: 'municipal', label: 'Municipal Corporation', color: 'badge-success' },
];

export const Authorities: React.FC = () => {
  const [authorities, setAuthorities] = useState<Authority[]>([]);
  const [loading, setLoading] = useState(false);
  const [showFilters, setShowFilters] = useState(false);
  const [searchParams, setSearchParams] = useState({
    query: '',
    state: '',
    district: '',
    authority_type: '',
  });

  const activeFilterCount = [searchParams.state, searchParams.district, searchParams.authority_type].filter(Boolean).length;

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const response = await authorityApi.search(searchParams);
      setAuthorities(response.data.authorities || []);
      if (response.data.authorities?.length === 0) {
        toast('No authorities found. Try adjusting your search.', { icon: '🔍' });
      }
    } catch (error) {
      console.error('Error searching authorities:', error);
      toast.error('Failed to search authorities. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const clearFilters = () => {
    setSearchParams({
      query: '',
      state: '',
      district: '',
      authority_type: '',
    });
    setAuthorities([]);
  };

  const getTypeBadgeClass = (type: string) => {
    const found = authorityTypes.find(t => t.value === type);
    return found?.color || 'badge-primary';
  };

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          className="flex items-center space-x-2 text-sm font-medium text-primary-600 bg-primary-50/80 px-4 py-1.5 rounded-full w-fit mb-4"
        >
          <Building2 className="w-4 h-4" />
          <span>Directory</span>
        </motion.div>
        <h1 className="text-3xl md:text-4xl font-bold text-legal-dark font-serif">Government Authorities</h1>
        <p className="text-gray-500 mt-2 max-w-2xl">
          Find and contact the right government office for your needs. Search across courts, police stations, consumer forums, and more.
        </p>
      </div>

      {/* Search Section */}
      <motion.div 
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="bg-white/90 backdrop-blur-sm rounded-2xl border border-gray-100 shadow-soft p-6"
      >
        <form onSubmit={handleSearch}>
          <div className="flex flex-col md:flex-row gap-4">
            <div className="flex-1 relative">
              <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input
                type="text"
                placeholder="Search by name, department, or location..."
                value={searchParams.query}
                onChange={(e) => setSearchParams({ ...searchParams, query: e.target.value })}
                className="input-field pl-11"
              />
            </div>
            <div className="flex gap-3">
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                type="button"
                onClick={() => setShowFilters(!showFilters)}
                className={`px-4 py-3 rounded-xl transition-all duration-200 flex items-center space-x-2 border-2 ${
                  showFilters || activeFilterCount > 0
                    ? 'bg-primary-50 border-primary-200 text-primary-600'
                    : 'bg-gray-50 border-gray-200 text-gray-700 hover:bg-gray-100'
                }`}
              >
                <Filter className="w-5 h-5" />
                <span className="hidden sm:inline">Filters</span>
                {activeFilterCount > 0 && (
                  <span className="w-5 h-5 bg-primary-500 text-white rounded-full text-xs flex items-center justify-center font-medium">
                    {activeFilterCount}
                  </span>
                )}
              </motion.button>
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                type="submit"
                className="btn-primary flex items-center space-x-2 px-6"
              >
                <Search className="w-5 h-5" />
                <span>Search</span>
              </motion.button>
            </div>
          </div>

          {/* Filters */}
          <motion.div
            initial={false}
            animate={{ height: showFilters ? 'auto' : 0, opacity: showFilters ? 1 : 0 }}
            transition={{ duration: 0.3, ease: 'easeInOut' }}
            className="overflow-hidden"
          >
            <div className="mt-5 pt-5 border-t border-gray-100 grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1.5">State</label>
                <input
                  type="text"
                  placeholder="e.g., Tamil Nadu"
                  value={searchParams.state}
                  onChange={(e) => setSearchParams({ ...searchParams, state: e.target.value })}
                  className="input-field"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1.5">District</label>
                <input
                  type="text"
                  placeholder="e.g., Chennai"
                  value={searchParams.district}
                  onChange={(e) => setSearchParams({ ...searchParams, district: e.target.value })}
                  className="input-field"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1.5">Authority Type</label>
                <select
                  value={searchParams.authority_type}
                  onChange={(e) => setSearchParams({ ...searchParams, authority_type: e.target.value })}
                  className="input-field"
                >
                  {authorityTypes.map((type) => (
                    <option key={type.value} value={type.value}>{type.label}</option>
                  ))}
                </select>
              </div>
            </div>
            <div className="mt-4 flex justify-end">
              <button
                type="button"
                onClick={clearFilters}
                className="text-sm text-gray-500 hover:text-gray-700 flex items-center space-x-1.5 px-3 py-1.5 rounded-lg hover:bg-gray-100 transition-colors"
              >
                <X className="w-4 h-4" />
                <span>Clear all filters</span>
              </button>
            </div>
          </motion.div>
        </form>
      </motion.div>

      {/* Results */}
      {loading ? (
        <div className="flex justify-center py-16">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="flex flex-col items-center space-y-3"
          >
            <div className="w-10 h-10 border-3 border-primary-500 border-t-transparent rounded-full animate-spin" />
            <span className="text-sm text-gray-500 font-medium">Searching authorities...</span>
          </motion.div>
        </div>
      ) : authorities.length > 0 ? (
        <motion.div
          variants={staggerContainer}
          initial="initial"
          animate="animate"
          className="grid grid-cols-1 md:grid-cols-2 gap-4"
        >
          {authorities.map((authority) => (
            <motion.div
              key={authority.id}
              variants={fadeInUp}
              className="authority-card group"
            >
              <div className="flex items-start justify-between mb-4">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center space-x-2 mb-1">
                    <Building2 className="w-4 h-4 text-primary-500 flex-shrink-0" />
                    <h3 className="font-semibold text-lg text-legal-dark truncate">{authority.name}</h3>
                  </div>
                  {authority.department && (
                    <p className="text-sm text-gray-500 ml-6">{authority.department}</p>
                  )}
                </div>
                <span className={`badge ${getTypeBadgeClass(authority.type)} ml-2 flex-shrink-0`}>
                  {authority.type}
                </span>
              </div>

              <div className="space-y-2.5 text-sm">
                {authority.address && (
                  <div className="flex items-start space-x-2.5 text-gray-600 group-hover:text-gray-700 transition-colors">
                    <MapPin className="w-4 h-4 mt-0.5 flex-shrink-0 text-gray-400" />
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
                    <Clock className="w-4 h-4 text-gray-400" />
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
                    <ChevronRight className="w-3 h-3 opacity-0 -ml-2 group-hover/website:opacity-100 group-hover/website:ml-0 transition-all" />
                  </a>
                )}
              </div>
            </motion.div>
          ))}
        </motion.div>
      ) : (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2 }}
          className="text-center py-16 bg-white/80 backdrop-blur-sm rounded-2xl border border-gray-100 shadow-soft"
        >
          {searchParams.query || searchParams.state || searchParams.district || searchParams.authority_type ? (
            <>
              <div className="w-20 h-20 bg-gray-50 rounded-3xl flex items-center justify-center mx-auto mb-4">
                <Building2 className="w-10 h-10 text-gray-300" />
              </div>
              <h3 className="text-lg font-semibold text-gray-700">No Authorities Found</h3>
              <p className="text-gray-500 mt-1 max-w-md mx-auto">
                We couldn't find any authorities matching your search. Try adjusting your filters or search terms.
              </p>
              <button
                onClick={clearFilters}
                className="mt-6 inline-flex items-center space-x-2 text-sm font-medium text-primary-600 hover:text-primary-700 bg-primary-50 px-5 py-2.5 rounded-xl hover:bg-primary-100 transition-colors"
              >
                <X className="w-4 h-4" />
                <span>Clear all filters</span>
              </button>
            </>
          ) : (
            <>
              <div className="w-20 h-20 bg-gradient-to-br from-primary-50 to-primary-100 rounded-3xl flex items-center justify-center mx-auto mb-4">
                <Search className="w-10 h-10 text-primary-400" />
              </div>
              <h3 className="text-lg font-semibold text-gray-700">Search for Authorities</h3>
              <p className="text-gray-500 mt-1 max-w-md mx-auto">
                Enter a search term above to find government offices, courts, police stations, and legal departments near you.
              </p>
              <div className="mt-6 flex flex-wrap justify-center gap-2">
                {['Court', 'Police Station', 'Consumer Forum', 'Labour Office'].map((suggestion) => (
                  <button
                    key={suggestion}
                    onClick={() => setSearchParams({ ...searchParams, query: suggestion })}
                    className="px-4 py-2 bg-gray-50 border border-gray-200 rounded-xl text-sm text-gray-600 hover:border-primary-300 hover:text-primary-600 hover:bg-primary-50 transition-all duration-200"
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </>
          )}
        </motion.div>
      )}
    </div>
  );
};