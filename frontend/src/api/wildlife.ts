import http from './http'
import type { WildlifeEntry, WildlifeWrite } from '@/types/wildlife'

export const fetchWildlifeTerms = async (): Promise<WildlifeEntry[]> => (await http.get('/wildlife-terms/simple')).data
export const createWildlifeTerm = async (payload: WildlifeWrite): Promise<WildlifeEntry> => (await http.post('/wildlife-terms/simple', payload)).data
export const updateWildlifeTerm = async (entry: WildlifeEntry): Promise<WildlifeEntry> => (await http.put(`/wildlife-terms/simple/${entry.id}`, entry)).data
