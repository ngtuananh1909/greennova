import { describe, expect, it } from 'vitest'
import type { HoproUser } from '../api/types'
import {
  buildMeetingRolePayload,
  findCreatorInDirectory,
  getOptionalInvitees,
} from './meetingWizardHelpers'

const makeUser = (
  id: string,
  employee_id: string,
  full_name: string,
  role: HoproUser['role']
): HoproUser => ({
  id,
  employee_id,
  full_name,
  department: 'BSR',
  role,
  font_scale: '1.0',
  must_change_password: false,
  voice_enrolled: false,
  voice_consent_active: false,
  is_locked: false,
})

describe('meetingWizardHelpers', () => {
  const dir: HoproUser[] = [
    makeUser('user-sec-1', 'sec_qa01', 'Tran Thi Thu Ky', 'secretary'),
    makeUser('user-chair-1', 'chair_qa01', 'Nguyen Van Chu Tri', 'chair'),
    makeUser('user-part-1', 'part_qa01', 'Le Van A', 'participant'),
  ]

  it('matches creator by employee_id even when /me id differs from directory User.id', () => {
    const found = findCreatorInDirectory(dir, {
      id: 'profile-uuid-different',
      employee_id: 'sec_qa01',
    })
    expect(found?.id).toBe('user-sec-1')
  })

  it('excludes creator from optional invitees list', () => {
    const creator = dir[0]
    const invitees = getOptionalInvitees(dir, creator, {
      id: 'profile-uuid-different',
      employee_id: 'sec_qa01',
    })
    expect(invitees.map((u) => u.id)).toEqual(['user-chair-1', 'user-part-1'])
  })

  it('submits explicit chair_id and secretary_id without duplicating them in participant_ids', () => {
    const payload = buildMeetingRolePayload({
      creatorDirUser: dir[0],
      creatorRole: 'secretary',
      selectedChairId: 'user-chair-1',
      selectedInviteeIds: ['user-chair-1', 'user-part-1', 'user-part-1', 'user-sec-1'],
    })
    expect(payload).toEqual({
      chair_id: 'user-chair-1',
      secretary_id: 'user-sec-1',
      participant_ids: ['user-part-1'],
    })
  })

  it('does not invent an arbitrary chair_id when none is selected', () => {
    const payload = buildMeetingRolePayload({
      creatorDirUser: dir[0],
      creatorRole: 'secretary',
      selectedChairId: '',
      selectedInviteeIds: ['user-part-1'],
    })
    expect(payload.chair_id).toBeUndefined()
    expect(payload.secretary_id).toBe('user-sec-1')
    expect(payload.participant_ids).toEqual(['user-part-1'])
  })
})
