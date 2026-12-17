export type AssetStatus = 'active' | 'archived' | 'pending_release' | 'released'
export interface DigitalAsset { id: string; name: string; category: string; status: AssetStatus; description?: string; fileName?: string; beneficiaryIds: string[] }
export type AuthStatus = 'invited' | 'verified' | 'revoked'
export interface Beneficiary { id: string; fullName: string; email: string; relationship: string; authStatus: AuthStatus }
export interface CheckIn { id: string; at: string; method: 'manual' | 'email' | 'wallet' }
export interface ReleaseConditions { inactivityDays: number; graceDays: number; requireBeneficiaryVerification: boolean; requiredApprovals: number }
export interface ReleaseRequest { id: string; assetId: string; beneficiaryId: string; status: 'pending' | 'verifying' | 'approved' | 'rejected' | 'released'; txHash?: string; createdAt: string }
export interface AppNotification { id: string; type: 'checkin' | 'deadline' | 'verification' | 'release'; message: string; read: boolean; at: string }
export interface User { id: string; name: string; email: string; role: 'user' | 'admin'; walletAddress?: string; emailVerified: boolean; authMethod?: 'email' | 'wallet' }