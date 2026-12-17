// src/stores/index.ts
import { defineListStore } from './factory'
import { assetsApi, beneficiariesApi, checkinApi, releaseApi, notificationsApi } from '@/services/api'
import type { DigitalAsset, Beneficiary, CheckIn, ReleaseRequest, AppNotification } from '@/types'
export { useAuthStore } from './auth'
export const useVaultStore = defineListStore<DigitalAsset>('vault', assetsApi)
export const useBeneficiaryStore = defineListStore<Beneficiary>('beneficiaries', beneficiariesApi)
// changed: pass the whole checkinApi so the store also gets create()
export const useCheckinStore = defineListStore<CheckIn>('checkins', checkinApi)
export const useReleaseStore = defineListStore<ReleaseRequest>('releases', { list: releaseApi.requests })
export const useNotificationStore = defineListStore<AppNotification>('notifications', { list: notificationsApi.list })