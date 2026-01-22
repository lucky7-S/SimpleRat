import type { Client, CommandEntry } from '../types';

const API_BASE = '/api';

export async function fetchClients(): Promise<Client[]> {
  const response = await fetch(`${API_BASE}/clients`);
  if (!response.ok) {
    throw new Error('Failed to fetch clients');
  }
  return response.json();
}

export async function fetchHistory(clientId: string): Promise<CommandEntry[]> {
  const response = await fetch(`${API_BASE}/clients/${clientId}/history`);
  if (!response.ok) {
    throw new Error('Failed to fetch history');
  }
  return response.json();
}

export async function sendCommand(clientId: string, command: string): Promise<{ id: string; status: string }> {
  const response = await fetch(`${API_BASE}/clients/${clientId}/command`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ command }),
  });
  if (!response.ok) {
    throw new Error('Failed to send command');
  }
  return response.json();
}

export function createSSEConnection(onMessage: (event: string, data: unknown) => void): EventSource {
  const eventSource = new EventSource(`${API_BASE}/events`);

  eventSource.addEventListener('client_connected', (e) => {
    onMessage('client_connected', JSON.parse(e.data));
  });

  eventSource.addEventListener('command_sent', (e) => {
    onMessage('command_sent', JSON.parse(e.data));
  });

  eventSource.addEventListener('command_response', (e) => {
    onMessage('command_response', JSON.parse(e.data));
  });

  return eventSource;
}
