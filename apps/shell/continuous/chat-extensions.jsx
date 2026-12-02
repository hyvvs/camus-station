"use client";
import {createContext} from 'react';
// Page chrome extensions use the native slot/context; no DOM reparenting.
export const ChatExtensionsContext=createContext(null);
