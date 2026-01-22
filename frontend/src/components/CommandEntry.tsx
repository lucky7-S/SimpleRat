import { format } from 'date-fns';
import type { CommandEntry as CommandEntryType } from '../types';

interface CommandEntryProps {
  entry: CommandEntryType;
}

export function CommandEntry({ entry }: CommandEntryProps) {
  const timestamp = format(entry.timestamp * 1000, 'HH:mm:ss');

  return (
    <div className="command-entry">
      <div className="command-header">
        <span className="command-time">[{timestamp}]</span>
        <span className="command-prompt">$</span>
        <span className="command-text">{entry.command}</span>
      </div>
      {entry.response !== null ? (
        <pre className="command-response">{entry.response}</pre>
      ) : (
        <div className="command-pending">Waiting for response...</div>
      )}
    </div>
  );
}
