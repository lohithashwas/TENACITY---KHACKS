"use client";
import {Suspense} from 'react';
import {PortalShell,RequireRole} from '../../portal-shell';
import CareDashboard from '../../care-dashboard';
export default function CarePage(){return <RequireRole role="patient"><PortalShell title="Medicines & nearby care" subtitle="Your next step, closer to home."><Suspense fallback={<p>Loading nearby care…</p>}><CareDashboard /></Suspense></PortalShell></RequireRole>;}
