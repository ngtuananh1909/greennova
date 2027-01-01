import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { hoproApi } from './client'
import type { MinutesDocument } from './types'

export const hoproKeys = {
  all: ['hopro'] as const,
  meetings: () => [...hoproKeys.all, 'meetings'] as const,
  meeting: (id: string) => [...hoproKeys.all, 'meeting', id] as const,
  minutesList: () => [...hoproKeys.all, 'minutes'] as const,
  minutes: (id: string) => [...hoproKeys.all, 'minutes', id] as const,
  pendingWords: () => [...hoproKeys.all, 'pending-words'] as const,
}

export function useMeetingsQuery() {
  return useQuery({
    queryKey: hoproKeys.meetings(),
    queryFn: () => hoproApi.listMeetings(),
  })
}

export function useMeetingDetailQuery(id: string | undefined) {
  return useQuery({
    queryKey: hoproKeys.meeting(id ?? ''),
    queryFn: () => hoproApi.getMeeting(id!),
    enabled: Boolean(id),
  })
}

export function useMinutesListQuery() {
  return useQuery({
    queryKey: hoproKeys.minutesList(),
    queryFn: () => hoproApi.listMinutes(),
  })
}

export function useMinutesQuery(id: string) {
  return useQuery({
    queryKey: hoproKeys.minutes(id),
    queryFn: () => hoproApi.getMinutes(id),
    enabled: Boolean(id),
  })
}

export function usePendingWordsQuery() {
  return useQuery({
    queryKey: hoproKeys.pendingWords(),
    queryFn: () => hoproApi.listPendingWords(),
  })
}

export function useDecideLlmSpanMutation(minutesId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      spanId,
      decision,
      customText,
      version,
    }: {
      spanId: string
      decision: 'approve' | 'reject' | 'edit'
      customText?: string
      version?: number
    }) => hoproApi.decideLlmSpan(minutesId, spanId, decision, customText, version),
    onSuccess: (data) => {
      if (data && typeof data === 'object' && 'review_spans' in data) {
        queryClient.setQueryData<MinutesDocument>(
          hoproKeys.minutes(minutesId),
          data as MinutesDocument
        )
      } else {
        void queryClient.invalidateQueries({
          queryKey: hoproKeys.minutes(minutesId),
        })
      }
    },
  })
}

export function useSendMinutesForSigningMutation(minutesId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => hoproApi.sendMinutesForSigning(minutesId),
    onSuccess: () => {
      queryClient.setQueryData<MinutesDocument | undefined>(
        hoproKeys.minutes(minutesId),
        (prev) => (prev ? { ...prev, status: 'waiting_sign' } : prev)
      )
      void queryClient.invalidateQueries({ queryKey: hoproKeys.minutesList() })
    },
  })
}
