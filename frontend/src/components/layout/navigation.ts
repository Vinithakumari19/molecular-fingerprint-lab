import type { ComponentType } from 'react'
import {
  Activity,
  FileChartColumn,
  Atom,
  BrainCircuit,
  Droplets,
  GitCompare,
  Home,
  LayoutDashboard,
} from 'lucide-react'

export interface NavItem {
  to: string
  label: string
  shortLabel: string
  group: 'Workspace' | 'Molecular Data' | 'Analysis & ML'
  icon: ComponentType<{ className?: string }>
  badge?: string
}

export const NAV_ITEMS: NavItem[] = [
  {
    to: '/',
    label: 'Landing & Vision',
    shortLabel: 'Home',
    group: 'Workspace',
    icon: Home,
  },
  {
    to: '/dashboard',
    label: 'Research Dashboard',
    shortLabel: 'Dashboard',
    group: 'Workspace',
    icon: LayoutDashboard,
  },
  {
    to: '/molecules',
    label: 'Molecule Explorer',
    shortLabel: 'Explorer',
    group: 'Molecular Data',
    icon: Atom,
    badge: 'Live',
  },
  {
    to: '/simulations',
    label: 'Simulation Workspace',
    shortLabel: 'Simulations',
    group: 'Molecular Data',
    icon: Activity,
  },
  {
    to: '/hydration',
    label: 'Hydration Analysis',
    shortLabel: 'Hydration',
    group: 'Analysis & ML',
    icon: Droplets,
  },
  {
    to: '/compare',
    label: 'Molecular Comparison',
    shortLabel: 'Compare',
    group: 'Analysis & ML',
    icon: GitCompare,
  },
  {
    to: '/results',
    label: 'Results & Provenance',
    shortLabel: 'Results',
    group: 'Analysis & ML',
    icon: FileChartColumn,
  },
  {
    to: '/ml-lab',
    label: 'Machine Learning Lab',
    shortLabel: 'ML Lab',
    group: 'Analysis & ML',
    icon: BrainCircuit,
  },
]

export const NAV_GROUPS: Array<NavItem['group']> = [
  'Workspace',
  'Molecular Data',
  'Analysis & ML',
]
