import type { HoproUser } from '../api/types'

/**
 * Matches the currently logged-in user against the participants directory.
 * Note: `/hopro/auth/me/` may return profile ID while `/hopro/participants-directory/`
 * returns core `User.id`, so `employee_id` is checked first when available.
 */
export function findCreatorInDirectory(
  directoryUsers: HoproUser[],
  currentUser: Pick<HoproUser, 'id' | 'employee_id'> | null | undefined
): HoproUser | undefined {
  if (!currentUser) return undefined
  const emp = currentUser.employee_id?.trim().toLowerCase()
  if (emp) {
    const byEmp = directoryUsers.find(
      (u) => u.employee_id?.trim().toLowerCase() === emp
    )
    if (byEmp) return byEmp
  }
  return directoryUsers.find((u) => u.id === currentUser.id)
}

/**
 * Returns optional invitees excluding the meeting creator so the creator is
 * never redundantly shown as a self-invitation checkbox.
 */
export function getOptionalInvitees(
  directoryUsers: HoproUser[],
  creatorDirUser: HoproUser | undefined,
  currentUser: Pick<HoproUser, 'id' | 'employee_id'> | null | undefined
): HoproUser[] {
  const creatorEmp = currentUser?.employee_id?.trim().toLowerCase()
  return directoryUsers.filter((u) => {
    if (creatorDirUser && u.id === creatorDirUser.id) return false
    if (currentUser && u.id === currentUser.id) return false
    if (creatorEmp && u.employee_id?.trim().toLowerCase() === creatorEmp) {
      return false
    }
    return true
  })
}

/**
 * Builds deduplicated participant_ids + explicit chair_id / secretary_id
 * without inventing arbitrary role assignments.
 */
export function buildMeetingRolePayload(params: {
  creatorDirUser?: HoproUser
  creatorRole?: string
  selectedChairId: string
  selectedInviteeIds: string[]
}): {
  chair_id?: string
  secretary_id?: string
  participant_ids: string[]
} {
  const { creatorDirUser, creatorRole, selectedChairId, selectedInviteeIds } =
    params

  const chairId = selectedChairId.trim() || undefined
  const secretaryId =
    creatorRole === 'secretary' && creatorDirUser?.id
      ? creatorDirUser.id
      : undefined

  const excluded = new Set<string>()
  if (creatorDirUser?.id) excluded.add(creatorDirUser.id)
  if (chairId) excluded.add(chairId)
  if (secretaryId) excluded.add(secretaryId)

  const uniqueParticipants = Array.from(
    new Set(selectedInviteeIds.filter((id) => Boolean(id) && !excluded.has(id)))
  )

  return {
    ...(chairId ? { chair_id: chairId } : {}),
    ...(secretaryId ? { secretary_id: secretaryId } : {}),
    participant_ids: uniqueParticipants,
  }
}
