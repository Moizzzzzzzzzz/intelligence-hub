import axios from 'axios';

const API_URL = 'http://localhost:8000';

const api = axios.create({
  baseURL: API_URL,
});

export const generateReport = (file, title) => {
  const formData = new FormData();
  formData.append('file', file);
  if (title) formData.append('title', title);
  return api.post('/report', formData, {
    responseType: 'blob',
  });
};

export const getHistory = () => api.get('/history/analyses');
export const getStats = () => api.get('/system/stats');

export default api;