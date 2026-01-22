import { useQuery } from '@tanstack/react-query';
import { fetchHistory } from '../api';

export function useHistory(clientId: string | null) {
  return useQuery({
    queryKey: ['history', clientId],
    queryFn: () => fetchHistory(clientId!),
    enabled: !!clientId,
    refetchInterval: 3000, // Poll every 3 seconds
  });
}
