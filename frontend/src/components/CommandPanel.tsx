import { useState, useRef, useEffect } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { sendCommand } from '../api';
import { useHistory } from '../hooks/useHistory';
import { CommandEntry } from './CommandEntry';

interface CommandPanelProps {
  clientId: string | null;
}

export function CommandPanel({ clientId }: CommandPanelProps) {
  const [input, setInput] = useState('');
  const historyEndRef = useRef<HTMLDivElement>(null);
  const queryClient = useQueryClient();

  const { data: history = [], isLoading } = useHistory(clientId);

  const mutation = useMutation({
    mutationFn: (command: string) => sendCommand(clientId!, command),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['history', clientId] });
    },
  });

  useEffect(() => {
    historyEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [history]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || !clientId) return;

    mutation.mutate(input.trim());
    setInput('');
  };

  if (!clientId) {
    return (
      <div className="command-panel-empty">
        <p>Select a client to view command history</p>
      </div>
    );
  }

  return (
    <div className="command-panel">
      <div className="command-header-bar">
        <h2>Client: {clientId}</h2>
      </div>

      <div className="command-history">
        {isLoading ? (
          <div className="loading">Loading history...</div>
        ) : history.length === 0 ? (
          <div className="empty-history">No commands sent yet</div>
        ) : (
          history.map((entry) => (
            <CommandEntry key={entry.id} entry={entry} />
          ))
        )}
        <div ref={historyEndRef} />
      </div>

      <form className="command-input-form" onSubmit={handleSubmit}>
        <span className="input-prompt">$</span>
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Enter command..."
          disabled={mutation.isPending}
          autoFocus
        />
        <button type="submit" disabled={mutation.isPending || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  );
}
