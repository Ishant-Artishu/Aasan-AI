import { create } from 'zustand'

interface UiState {
  selectedTableId: string | null
  activeJobId: string | null
  aiDrawerOpen: boolean
  highlightedTableIds: string[]
  setSelectedTableId: (tableId: string | null) => void
  setActiveJobId: (jobId: string | null) => void
  setAiDrawerOpen: (open: boolean) => void
  setHighlightedTableIds: (ids: string[]) => void
}

export const useUiStore = create<UiState>((set) => ({
  selectedTableId: null,
  activeJobId: null,
  aiDrawerOpen: false,
  highlightedTableIds: [],
  setSelectedTableId: (selectedTableId) => set({ selectedTableId }),
  setActiveJobId: (activeJobId) => set({ activeJobId }),
  setAiDrawerOpen: (aiDrawerOpen) => set({ aiDrawerOpen }),
  setHighlightedTableIds: (highlightedTableIds) => set({ highlightedTableIds }),
}))
