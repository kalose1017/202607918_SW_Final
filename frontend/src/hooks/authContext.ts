import { createContext } from 'react';
import type { UserRead } from '../types/api';

export interface AuthState {
  user: UserRead | null;
  login: (username: string, password: string) => Promise<UserRead>;
  logout: () => void;
}

export const AuthContext = createContext<AuthState | null>(null);
