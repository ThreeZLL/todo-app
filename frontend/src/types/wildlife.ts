export type WildlifeLibrary = 'risk' | 'exclusion'
export interface WildlifeWrite {
  library: WildlifeLibrary
  name: string
  aliases: string[]
  enabled: boolean
}
export interface WildlifeEntry extends WildlifeWrite { id: string; version: number }
