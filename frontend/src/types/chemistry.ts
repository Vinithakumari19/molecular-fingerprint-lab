export interface MoleculeRecord {
  id: string
  name: string
  category: string
  formula: string
  molecular_weight: number
  smiles: string
  description: string
  pubchem_cid?: number | null
  isomer_group?: string | null
  structure_file?: string | null
}

export interface CategorySummary {
  id: string
  name: string
  description: string
  molecule_count: number
  molecule_ids: string[]
}

export interface HealthResponse {
  status: string
  molecules_loaded: number
  categories_count: number
}

export interface MoleculesResponse {
  count: number
  molecules: MoleculeRecord[]
}

export interface CategoriesResponse {
  count: number
  categories: CategorySummary[]
}

export interface CompareResponse {
  status: 'success' | 'data_not_available' | 'error'
  message?: string
  comparison?: Record<string, Record<string, number>>
}
