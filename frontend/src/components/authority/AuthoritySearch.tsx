import React from 'react';
import { motion } from 'framer-motion';
import { Search, Filter, X, Building2 } from 'lucide-react';

interface SearchParams {
  query: string;
  state: string;
  district: string;
  authority_type: string;
}

interface AuthoritySearchProps {
  searchParams: SearchParams;
  setSearchParams: (params: SearchParams) => void;
  onSearch: (e: React.FormEvent) => void;
  showFilters: boolean;
  setShowFilters: (show: boolean) => void;
  clearFilters: () => void;
  activeFilterCount: number;
}

const authorityTypes = [
  { value: '', label: 'All Types' },
  { value: 'court', label: 'Court' },
  { value: 'police', label: 'Police Station' },
  { value: 'consumer', label: 'Consumer Forum' },
  { value: 'labour', label: 'Labour Department' },
  { value: 'rti', label: 'RTI Office' },
  { value: 'municipal', label: 'Municipal Corporation' },
];

export const AuthoritySearch: React.FC<AuthoritySearchProps> = ({
  searchParams,
  setSearchParams,
  onSearch,
  showFilters,
  setShowFilters,
  clearFilters,
  activeFilterCount,
}) => {
  return (
    <motion.div 
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="bg-white/90 backdrop-blur-sm rounded-2xl border border-gray-100 shadow-soft p-6"
    >
      <form onSubmit={onSearch}>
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

        {/* Filters Panel */}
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
  );
};