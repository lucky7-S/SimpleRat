import { useState, useEffect } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { useClients } from './hooks/useClients';
import { ClientList } from './components/ClientList';
import { CommandPanel } from './components/CommandPanel';
import { createSSEConnection } from './api';
import type { ClientConnectedEvent, CommandResponseEvent } from './types';
import './App.css';

function App() {
  const [selectedClientId, setSelectedClientId] = useState<string | null>(null);
  const queryClient = useQueryClient();
  const { data: clients = [], isLoading, error } = useClients();

  useEffect(() => {
    const eventSource = createSSEConnection((eventType, data) => {
      if (eventType === 'client_connected') {
        const event = data as ClientConnectedEvent;
        console.log('Client connected:', event.client_id);
        queryClient.invalidateQueries({ queryKey: ['clients'] });
      } else if (eventType === 'command_response') {
        const event = data as CommandResponseEvent;
        queryClient.invalidateQueries({ queryKey: ['history', event.client_id] });
      } else if (eventType === 'command_sent') {
        queryClient.invalidateQueries({ queryKey: ['history'] });
      }
    });

    return () => {
      eventSource.close();
    };
  }, [queryClient]);

  return (
    <div className="app">
      <header className="app-header">
        <h1>RAT Dashboard</h1>
        <span className="client-count">
          {clients.filter((c) => c.online).length} / {clients.length} online
        </span>
      </header>

      <div className="app-content">
        <aside className="sidebar">
          <h2>Clients</h2>
          {isLoading ? (
            <div className="loading">Loading...</div>
          ) : error ? (
            <div className="error">Failed to load clients</div>
          ) : (
            <ClientList
              clients={clients}
              selectedId={selectedClientId}
              onSelect={setSelectedClientId}
            />
          )}
        </aside>

        <main className="main-panel">
          <CommandPanel clientId={selectedClientId} />
        </main>
      </div>
    </div>
  );
}

export default App;
