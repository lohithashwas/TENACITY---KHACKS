'use client';
import Link from 'next/link';
import { RequireRole } from '../../portal-shell';
import AutoCareWorkspace from '../../admin/autocare/workspace';
import '../../admin/admin.css';
export default function DoctorAutocare() {
  return <RequireRole role="doctor"><main className="admin-page ac-doctor-page" style={{ display: 'block' }}><Link href="/doctor">← Doctor dashboard</Link><AutoCareWorkspace doctorView /></main></RequireRole>;
}
