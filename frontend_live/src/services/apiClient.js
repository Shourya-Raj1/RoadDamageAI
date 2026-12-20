import axios from 'axios';

export const getStoredApiBaseUrl = () => window.location.origin + '/backend-api';
export const setStoredApiBaseUrl = () => getStoredApiBaseUrl();
export const getStoredConnectionMode = () => 'live';
export const setStoredConnectionMode = () => {};
export const createApiClient = (baseURL) => axios.create({
  baseURL: baseURL || getStoredApiBaseUrl(),
  timeout: 0,
  headers: { Accept: 'application/json' },
});
export const apiClient = createApiClient();
