import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  getStoredApiBaseUrl,
  getStoredConnectionMode,
  setStoredApiBaseUrl,
  setStoredConnectionMode,
} from '../services/apiClient';
import {
  checkBackendHealth,
  getGpsMode,
  syncGpsModeWithBackend,
} from '../services/roadDamageService';

const RoadDamageContext = createContext(undefined);

export function RoadDamageProvider({ children }) {
  const [apiBaseUrl, setApiBaseUrlState] = useState(() => getStoredApiBaseUrl());
  const [connectionMode, setConnectionModeState] = useState(() =>
    getStoredConnectionMode()
  );
  const [gpsMode, setGpsModeState] = useState(getGpsMode);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [dataRevision, setDataRevision] = useState(0);
  const [backendHealth, setBackendHealth] = useState({
    connected: false,
    status: 'unreachable',
    model_name: 'YOLO26s',
    database: 'SQLite',
    gps_mode: 'simulated',
    message: 'Not checked yet',
  });

  const refreshHealth = useCallback(
    async (overrideUrl) => {
      const target = overrideUrl ?? apiBaseUrl;
      const status = await checkBackendHealth(target);
      setBackendHealth(status);
      return status;
    },
    [apiBaseUrl]
  );

  useEffect(() => {
    if (connectionMode !== 'preview') {
      void refreshHealth();
    }
  }, [connectionMode, refreshHealth]);

  const setApiBaseUrl = useCallback((url) => {
    const saved = setStoredApiBaseUrl(url);
    setApiBaseUrlState(saved);
  }, []);

  const setConnectionMode = useCallback((mode) => {
    setStoredConnectionMode(mode);
    setConnectionModeState(mode);
  }, []);

  const setGpsMode = useCallback(async (mode) => {
    setGpsModeState(mode);
    await syncGpsModeWithBackend(mode);
    setDataRevision(n => n + 1);
  }, []);

  const bumpDataRevision = useCallback(() => {
    setDataRevision((n) => n + 1);
  }, []);

  return (
    <RoadDamageContext.Provider
      value={{
        apiBaseUrl,
        setApiBaseUrl,
        connectionMode,
        setConnectionMode,
        gpsMode,
        setGpsMode,
        backendHealth,
        refreshHealth,
        isSettingsOpen,
        setIsSettingsOpen,
        dataRevision,
        bumpDataRevision,
      }}
    >
      {children}
    </RoadDamageContext.Provider>
  );
}

export function useRoadDamage() {
  const ctx = useContext(RoadDamageContext);
  if (!ctx) {
    throw new Error('useRoadDamage must be used within RoadDamageProvider');
  }
  return ctx;
}
