export interface Client {
  id: string;
  first_seen: number;
  last_seen: number;
  online: boolean;
}

export interface CommandEntry {
  id: string;
  command: string;
  timestamp: number;
  response: string | null;
  response_time?: number;
}

export interface SSEEvent {
  type: 'client_connected' | 'command_sent' | 'command_response';
  data: unknown;
}

export interface ClientConnectedEvent {
  client_id: string;
}

export interface CommandSentEvent {
  client_id: string;
  command: CommandEntry;
}

export interface CommandResponseEvent {
  client_id: string;
  cmd_id: string;
  response: string;
}
