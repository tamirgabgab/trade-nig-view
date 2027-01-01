import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiGet, apiPost, checked, type Schemas } from './client.ts';

/**
 * Settings › Phone (PH1, ADR 0320), `/api/phone`: whether the phone's door is open, the code that
 * pairs one and the phones that were paired. The computer's alone: the door refuses it.
 */
export type PhoneState = Schemas['PhoneState'];

const KEY = ['phone'];
const parse = (body: unknown) => checked(body, 'phones', 'phone') as PhoneState;

/** While a code is on the screen the phone may use it at any moment. */
export const usePhone = () =>
  useQuery({
    queryKey: KEY,
    queryFn: ({ signal }) => apiGet('/phone', parse, { signal }),
    staleTime: 0,
    refetchInterval: (query) => (query.state.data?.code ? 1500 : false),
  });

/** Ask for a code, or disconnect a phone; the answer is the new state. */
export function usePhoneActions() {
  const client = useQueryClient();
  const onSuccess = (state: PhoneState) => client.setQueryData(KEY, state);
  return {
    showCode: useMutation({ mutationFn: () => apiPost('/phone/code', {}, parse), onSuccess }),
    disconnect: useMutation({
      mutationFn: (id: string) =>
        apiGet(`/phone/paired/${encodeURIComponent(id)}`, parse, { method: 'DELETE' }),
      onSuccess,
    }),
  };
}
