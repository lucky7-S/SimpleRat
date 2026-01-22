import { useQuery } from '@tanstack/react-query';
import { fetchClients } from '../api';

export function useClients() {
  return useQuery({
    queryKey: ['clients'],
    queryFn: fetchClients,
    refetchInterval: 5000, // Poll every 5 seconds
  });
}
