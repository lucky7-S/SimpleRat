import { formatDistanceToNow } from 'date-fns';
import type { Client } from '../types';

interface ClientListProps {
  clients: Client[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

export function ClientList({ clients, selectedId, onSelect }: ClientListProps) {
  if (clients.length === 0) {
    return (
      <div className="client-list-empty">
        <p>No clients connected</p>
        <p className="hint">Start a client to see it here</p>
      </div>
    );
  }

  return (
    <ul className="client-list">
      {clients.map((client) => (
        <li
          key={client.id}
          className={`client-item ${selectedId === client.id ? 'selected' : ''} ${client.online ? 'online' : 'offline'}`}
          onClick={() => onSelect(client.id)}
        >
          <div className="client-status">
            <span className={`status-dot ${client.online ? 'online' : 'offline'}`} />
            <span className="client-id">{client.id}</span>
          </div>
          <div className="client-meta">
            Last seen: {formatDistanceToNow(client.last_seen * 1000, { addSuffix: true })}
          </div>
        </li>
      ))}
    </ul>
  );
}
