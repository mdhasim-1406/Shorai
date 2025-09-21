import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Trash2, ExternalLink, Eye, Search, Download } from 'lucide-react';

const SavedSites = ({ onSelectSite }) => {
  const [savedSites, setSavedSites] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedSite, setSelectedSite] = useState(null);
  const [isPreviewMode, setIsPreviewMode] = useState(false);

  // Load saved sites from IndexedDB on component mount
  useEffect(() => {
    loadSavedSites();
  }, []);

  const loadSavedSites = async () => {
    try {
      const sites = await getSavedSitesFromDB();
      setSavedSites(sites);
    } catch (error) {
      console.error('Error loading saved sites:', error);
    }
  };

  // IndexedDB operations
  const openDB = () => {
    return new Promise((resolve, reject) => {
      const request = indexedDB.open('ShoraiDB', 1);
      
      request.onupgradeneeded = (event) => {
        const db = event.target.result;
        if (!db.objectStoreNames.contains('portfolios')) {
          const store = db.createObjectStore('portfolios', { keyPath: 'id' });
          store.createIndex('username', 'username', { unique: false });
          store.createIndex('createdAt', 'createdAt', { unique: false });
        }
      };
      
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
  };

  const getSavedSitesFromDB = async () => {
    const db = await openDB();
    const transaction = db.transaction(['portfolios'], 'readonly');
    const store = transaction.objectStore('portfolios');
    
    return new Promise((resolve, reject) => {
      const request = store.getAll();
      request.onsuccess = () => resolve(request.result || []);
      request.onerror = () => reject(request.error);
    });
  };

  const deleteSiteFromDB = async (id) => {
    const db = await openDB();
    const transaction = db.transaction(['portfolios'], 'readwrite');
    const store = transaction.objectStore('portfolios');
    
    return new Promise((resolve, reject) => {
      const request = store.delete(id);
      request.onsuccess = () => resolve();
      request.onerror = () => reject(request.error);
    });
  };

  const handleDelete = async (siteId) => {
    try {
      await deleteSiteFromDB(siteId);
      setSavedSites(sites => sites.filter(site => site.id !== siteId));
      if (selectedSite?.id === siteId) {
        setSelectedSite(null);
        setIsPreviewMode(false);
      }
    } catch (error) {
      console.error('Error deleting site:', error);
    }
  };

  const handlePreview = (site) => {
    setSelectedSite(site);
    setIsPreviewMode(true);
  };

  const handleEdit = (site) => {
    onSelectSite(site);
  };

  const handleDownload = (site) => {
    const htmlContent = `
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>${site.username}'s Portfolio</title>
    <script src="https://unpkg.com/react@18/umd/react.development.js"></script>
    <script src="https://unpkg.com/react-dom@18/umd/react-dom.development.js"></script>
    <script src="https://unpkg.com/@babel/standalone/babel.min.js"></script>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', sans-serif; }
    </style>
</head>
<body>
    <div id="root"></div>
    <script type="text/babel">
        ${site.generatedCode}
        
        ReactDOM.render(<Portfolio />, document.getElementById('root'));
    </script>
</body>
</html>`;

    const blob = new Blob([htmlContent], { type: 'text/html' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${site.username}-portfolio.html`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const filteredSites = savedSites.filter(site =>
    site.username.toLowerCase().includes(searchTerm.toLowerCase()) ||
    (site.userData?.name || '').toLowerCase().includes(searchTerm.toLowerCase())
  );

  const formatDate = (dateString) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  if (isPreviewMode && selectedSite) {
    return (
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 bg-black bg-opacity-50 z-50 flex items-center justify-center p-4"
      >
        <motion.div
          initial={{ scale: 0.95, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          exit={{ scale: 0.95, opacity: 0 }}
          className="bg-white dark:bg-gray-800 rounded-lg shadow-xl max-w-4xl w-full max-h-[90vh] overflow-hidden"
        >
          <div className="flex items-center justify-between p-4 border-b border-gray-200 dark:border-gray-700">
            <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
              Preview: {selectedSite.username}'s Portfolio
            </h3>
            <button
              onClick={() => setIsPreviewMode(false)}
              className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
            >
              ✕
            </button>
          </div>
          <div className="p-4 overflow-auto max-h-[calc(90vh-120px)]">
            <iframe
              srcDoc={`
                <!DOCTYPE html>
                <html>
                <head>
                  <script src="https://unpkg.com/react@18/umd/react.development.js"></script>
                  <script src="https://unpkg.com/react-dom@18/umd/react-dom.development.js"></script>
                  <script src="https://unpkg.com/@babel/standalone/babel.min.js"></script>
                  <script src="https://cdn.tailwindcss.com"></script>
                  <style>body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', sans-serif; }</style>
                </head>
                <body>
                  <div id="root"></div>
                  <script type="text/babel">
                    ${selectedSite.generatedCode}
                    ReactDOM.render(<Portfolio />, document.getElementById('root'));
                  </script>
                </body>
                </html>
              `}
              className="w-full h-96 border rounded-lg"
              title={`${selectedSite.username} Portfolio Preview`}
            />
          </div>
        </motion.div>
      </motion.div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="max-w-6xl mx-auto p-6"
    >
      <div className="mb-8">
        <h2 className="text-3xl font-bold text-gray-900 dark:text-white mb-4">
          Saved Portfolios
        </h2>
        
        <div className="relative">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400 w-5 h-5" />
          <input
            type="text"
            placeholder="Search by username or name..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-10 pr-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white placeholder-gray-500 focus:ring-2 focus:ring-purple-500 focus:border-transparent"
          />
        </div>
      </div>

      {filteredSites.length === 0 ? (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="text-center py-12"
        >
          <div className="text-6xl mb-4">📂</div>
          <h3 className="text-xl font-semibold text-gray-900 dark:text-white mb-2">
            {savedSites.length === 0 ? 'No Saved Portfolios' : 'No Results Found'}
          </h3>
          <p className="text-gray-600 dark:text-gray-400">
            {savedSites.length === 0 
              ? 'Start by generating a portfolio to save it here.'
              : 'Try adjusting your search terms.'}
          </p>
        </motion.div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          <AnimatePresence>
            {filteredSites.map((site, index) => (
              <motion.div
                key={site.id}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -20 }}
                transition={{ delay: index * 0.1 }}
                className="bg-white dark:bg-gray-800 rounded-lg shadow-lg hover:shadow-xl transition-shadow duration-300 overflow-hidden"
              >
                <div className="p-6">
                  <div className="flex items-start justify-between mb-4">
                    <div>
                      <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
                        {site.userData?.name || site.username}
                      </h3>
                      <p className="text-sm text-gray-600 dark:text-gray-400">
                        @{site.username}
                      </p>
                    </div>
                    <div className="w-12 h-12 bg-gradient-to-br from-purple-500 to-pink-500 rounded-full flex items-center justify-center text-white font-bold text-lg">
                      {(site.userData?.name || site.username).charAt(0).toUpperCase()}
                    </div>
                  </div>
                  
                  <div className="mb-4">
                    <p className="text-xs text-gray-500 dark:text-gray-400 mb-2">
                      Created: {formatDate(site.createdAt)}
                    </p>
                    {site.userData?.bio && (
                      <p className="text-sm text-gray-600 dark:text-gray-300 line-clamp-2">
                        {site.userData.bio}
                      </p>
                    )}
                  </div>

                  <div className="flex items-center justify-between space-x-2">
                    <div className="flex space-x-2">
                      <button
                        onClick={() => handlePreview(site)}
                        className="p-2 bg-blue-100 dark:bg-blue-900 text-blue-600 dark:text-blue-400 rounded-lg hover:bg-blue-200 dark:hover:bg-blue-800 transition-colors"
                        title="Preview"
                      >
                        <Eye className="w-4 h-4" />
                      </button>
                      
                      <button
                        onClick={() => handleEdit(site)}
                        className="p-2 bg-green-100 dark:bg-green-900 text-green-600 dark:text-green-400 rounded-lg hover:bg-green-200 dark:hover:bg-green-800 transition-colors"
                        title="Edit"
                      >
                        <ExternalLink className="w-4 h-4" />
                      </button>
                      
                      <button
                        onClick={() => handleDownload(site)}
                        className="p-2 bg-purple-100 dark:bg-purple-900 text-purple-600 dark:text-purple-400 rounded-lg hover:bg-purple-200 dark:hover:bg-purple-800 transition-colors"
                        title="Download"
                      >
                        <Download className="w-4 h-4" />
                      </button>
                    </div>
                    
                    <button
                      onClick={() => handleDelete(site.id)}
                      className="p-2 bg-red-100 dark:bg-red-900 text-red-600 dark:text-red-400 rounded-lg hover:bg-red-200 dark:hover:bg-red-800 transition-colors"
                      title="Delete"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              </motion.div>
            ))}
          </AnimatePresence>
        </div>
      )}
    </motion.div>
  );
};

export default SavedSites;
