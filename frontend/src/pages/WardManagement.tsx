import { useMemo, useState, type FormEvent } from "react";
import {
  useBedsQuery,
  useCreateBedAdminMutation,
  useCreateWardMutation,
  useCreateWardTypeMutation,
  useDeactivateBedMutation,
  useUpdateBedAdminMutation,
  useUpdateWardMutation,
  useUpdateWardTypeMutation,
  useWardTypesQuery,
  useWardsQuery,
} from "@/api/queries";
import type { WardInput } from "@/api/queries";
import { useAuth } from "@/context/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

const EMPTY_WARD: WardInput = {
  code: "",
  name: "",
  ward_type: "",
  floor: "",
  department: "",
  building: "",
  restrictions: [],
  bed_code_prefix: "BED",
  bed_number_width: 3,
};

function errorText(error: unknown): string {
  return error instanceof Error ? error.message : "The request could not be completed.";
}

export function WardManagement() {
  const { user } = useAuth();
  const isAdmin = user?.role === "OPERATIONS_ADMIN";
  const wardsQuery = useWardsQuery(Boolean(isAdmin));
  const wardTypesQuery = useWardTypesQuery(Boolean(isAdmin));
  const bedsQuery = useBedsQuery();
  const createWard = useCreateWardMutation();
  const updateWard = useUpdateWardMutation();
  const createWardType = useCreateWardTypeMutation();
  const updateWardType = useUpdateWardTypeMutation();
  const createBed = useCreateBedAdminMutation();
  const updateBed = useUpdateBedAdminMutation();
  const deactivateBed = useDeactivateBedMutation();
  const [form, setForm] = useState<WardInput>(EMPTY_WARD);
  const [editingWardId, setEditingWardId] = useState<string | null>(null);
  const [typeCode, setTypeCode] = useState("");
  const [typeName, setTypeName] = useState("");
  const [typeNameEdits, setTypeNameEdits] = useState<Record<string, string>>({});
  const [newBedWardId, setNewBedWardId] = useState("");
  const [newBedRoom, setNewBedRoom] = useState("");
  const [bedEdits, setBedEdits] = useState<Record<string, { wardId: string; room: string }>>({});

  const activeWards = useMemo(
    () => wardsQuery.data?.filter((ward) => ward.active) ?? [],
    [wardsQuery.data]
  );
  const activeTypes = useMemo(
    () => wardTypesQuery.data?.filter((wardType) => wardType.active) ?? [],
    [wardTypesQuery.data]
  );
  const activeBeds = bedsQuery.data ?? [];
  const inactiveBedsQuery = useBedsQuery({ include_inactive: true });
  const inactiveBeds = isAdmin ? (inactiveBedsQuery.data ?? []).filter((bed) => !bed.active) : [];
  const operationError = [
    createWard.error,
    updateWard.error,
    createWardType.error,
    updateWardType.error,
    createBed.error,
    updateBed.error,
    deactivateBed.error,
  ].find(Boolean);

  function submitWard(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const wardInput = {
      ...form,
      restrictions: form.restrictions,
    };
    if (editingWardId) {
      const { code: _code, ...changes } = wardInput;
      updateWard.mutate(
        { wardId: editingWardId, changes },
        { onSuccess: () => { setEditingWardId(null); setForm(EMPTY_WARD); } }
      );
    } else {
      createWard.mutate(wardInput, {
        onSuccess: () => { setForm(EMPTY_WARD); setNewBedWardId(""); },
      });
    }
  }

  function startEditing(wardId: string) {
    const ward = wardsQuery.data?.find((item) => item.id === wardId);
    if (!ward) return;
    setEditingWardId(ward.id);
    setForm({
      code: ward.code,
      name: ward.name,
      ward_type: ward.ward_type,
      floor: ward.floor,
      department: ward.department,
      building: ward.building,
      restrictions: ward.restrictions,
      bed_code_prefix: ward.bed_code_prefix,
      bed_number_width: ward.bed_number_width,
    });
  }

  function submitWardType(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    createWardType.mutate(
      { code: typeCode.toUpperCase(), name: typeName.trim() },
      { onSuccess: () => { setTypeCode(""); setTypeName(""); } }
    );
  }

  function submitBed(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    createBed.mutate(
      { ward_id: newBedWardId, room_number: newBedRoom.trim() },
      { onSuccess: () => setNewBedRoom("") }
    );
  }

  if (wardsQuery.isLoading || wardTypesQuery.isLoading || bedsQuery.isLoading) {
    return <p className="text-sm text-slate-600">Loading ward and bed information...</p>;
  }
  if (wardsQuery.isError || wardTypesQuery.isError || bedsQuery.isError) {
    return <p role="alert" className="text-sm text-rose-700">Unable to load ward management information.</p>;
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Ward Management</h1>
        <p className="mt-1 text-sm text-slate-600">
          Configure hospital units, ward classifications, bed capacity, and transfers.
        </p>
      </header>

      {operationError && (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {errorText(operationError)}
        </p>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Ward Types</CardTitle>
            <CardDescription>Configurable classifications used by individual wards.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap gap-2">
              {wardTypesQuery.data?.map((wardType) => (
                <div key={wardType.id} className="flex items-center gap-2 rounded-full border px-3 py-1.5">
                  {isAdmin && wardType.active ? (
                    <>
                      <input
                        aria-label={`Ward type name ${wardType.code}`}
                        value={typeNameEdits[wardType.id] ?? wardType.name}
                        onChange={(event) =>
                          setTypeNameEdits({
                            ...typeNameEdits,
                            [wardType.id]: event.target.value,
                          })
                        }
                        className="w-36 rounded border border-slate-300 px-2 py-1 text-sm"
                      />
                      <button
                        type="button"
                        className="text-xs text-teal-700 underline"
                        disabled={!typeNameEdits[wardType.id]?.trim() || updateWardType.isPending}
                        onClick={() =>
                          updateWardType.mutate(
                            {
                              wardTypeId: wardType.id,
                              name: (typeNameEdits[wardType.id] ?? wardType.name).trim(),
                            },
                            {
                              onSuccess: () =>
                                setTypeNameEdits((edits) => {
                                  const next = { ...edits };
                                  delete next[wardType.id];
                                  return next;
                                }),
                            }
                          )
                        }
                      >
                        Save
                      </button>
                    </>
                  ) : (
                    <span className="text-sm">{wardType.name}</span>
                  )}
                  {!wardType.active && <Badge variant="neutral">Inactive</Badge>}
                  {isAdmin && wardType.active && (
                    <button
                      type="button"
                      className="text-xs text-rose-700 underline"
                      onClick={() => updateWardType.mutate({ wardTypeId: wardType.id, active: false })}
                    >
                      Deactivate
                    </button>
                  )}
                </div>
              ))}
            </div>
            {isAdmin && (
              <form className="grid gap-2 sm:grid-cols-[1fr_1fr_auto]" onSubmit={submitWardType}>
                <input required minLength={2} maxLength={32} pattern="[A-Za-z0-9_]+" aria-label="Ward type code" placeholder="PAEDIATRIC" value={typeCode} onChange={(event) => setTypeCode(event.target.value)} className="rounded-md border border-slate-300 px-3 py-2 text-sm" />
                <input required minLength={2} maxLength={80} aria-label="Ward type name" placeholder="Paediatric" value={typeName} onChange={(event) => setTypeName(event.target.value)} className="rounded-md border border-slate-300 px-3 py-2 text-sm" />
                <Button type="submit" size="sm" disabled={createWardType.isPending}>Add type</Button>
              </form>
            )}
          </CardContent>
        </Card>

        {isAdmin && (
          <Card>
            <CardHeader>
              <CardTitle>{editingWardId ? "Edit Ward" : "Add Ward"}</CardTitle>
              <CardDescription>Bed IDs are generated from the ward prefix and sequence settings.</CardDescription>
            </CardHeader>
            <CardContent>
              <form className="grid gap-3 sm:grid-cols-2" onSubmit={submitWard}>
                <input required disabled={Boolean(editingWardId)} minLength={2} maxLength={32} aria-label="Ward code" placeholder="Ward code" value={form.code} onChange={(event) => setForm({ ...form, code: event.target.value.toUpperCase() })} className="rounded-md border border-slate-300 px-3 py-2 text-sm" />
                <input required minLength={2} maxLength={120} aria-label="Ward name" placeholder="Ward name" value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} className="rounded-md border border-slate-300 px-3 py-2 text-sm" />
                <select required aria-label="Ward type" value={form.ward_type} onChange={(event) => setForm({ ...form, ward_type: event.target.value })} className="rounded-md border border-slate-300 px-3 py-2 text-sm">
                  <option value="">Select type</option>
                  {activeTypes.map((type) => <option key={type.id} value={type.code}>{type.name}</option>)}
                </select>
                <input required aria-label="Department" placeholder="Department" value={form.department} onChange={(event) => setForm({ ...form, department: event.target.value })} className="rounded-md border border-slate-300 px-3 py-2 text-sm" />
                <input required aria-label="Building" placeholder="Building" value={form.building} onChange={(event) => setForm({ ...form, building: event.target.value })} className="rounded-md border border-slate-300 px-3 py-2 text-sm" />
                <input required aria-label="Floor" placeholder="Floor" value={form.floor} onChange={(event) => setForm({ ...form, floor: event.target.value })} className="rounded-md border border-slate-300 px-3 py-2 text-sm" />
                <input required aria-label="Bed ID prefix" placeholder="Bed ID prefix" value={form.bed_code_prefix} onChange={(event) => setForm({ ...form, bed_code_prefix: event.target.value.toUpperCase() })} className="rounded-md border border-slate-300 px-3 py-2 text-sm" />
                <label className="text-xs text-slate-600">
                  Bed number digits
                  <input type="number" min={1} max={8} required value={form.bed_number_width} onChange={(event) => setForm({ ...form, bed_number_width: Number(event.target.value) })} className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm" />
                </label>
                <input aria-label="Ward restrictions" placeholder="Restrictions, separated by commas" value={form.restrictions.join(", ")} onChange={(event) => setForm({ ...form, restrictions: event.target.value.split(",").map((value) => value.trim()).filter(Boolean) })} className="rounded-md border border-slate-300 px-3 py-2 text-sm sm:col-span-2" />
                <div className="flex gap-2 sm:col-span-2">
                  <Button type="submit" disabled={createWard.isPending || updateWard.isPending}>
                    {editingWardId ? "Save ward" : "Create ward"}
                  </Button>
                  {editingWardId && <Button type="button" variant="secondary" onClick={() => { setEditingWardId(null); setForm(EMPTY_WARD); }}>Cancel</Button>}
                </div>
              </form>
            </CardContent>
          </Card>
        )}
      </div>

      {isAdmin && activeWards.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Add Bed</CardTitle>
            <CardDescription>New beds start not ready; readiness remains controlled by the approved turnover workflow.</CardDescription>
          </CardHeader>
          <CardContent>
            <form className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]" onSubmit={submitBed}>
              <select required aria-label="Destination ward" value={newBedWardId} onChange={(event) => setNewBedWardId(event.target.value)} className="rounded-md border border-slate-300 px-3 py-2 text-sm">
                <option value="">Select a ward</option>
                {activeWards.map((ward) => <option key={ward.id} value={ward.id}>{ward.name} ({ward.code})</option>)}
              </select>
              <input required aria-label="Room number" placeholder="Room number" value={newBedRoom} onChange={(event) => setNewBedRoom(event.target.value)} className="rounded-md border border-slate-300 px-3 py-2 text-sm" />
              <Button type="submit" disabled={createBed.isPending}>Add bed</Button>
            </form>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-4">
        {wardsQuery.data?.map((ward) => (
          <Card key={ward.id} className={!ward.active ? "opacity-70" : ""}>
            <CardHeader>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <CardTitle>{ward.name} <span className="text-sm font-normal text-slate-500">({ward.code})</span></CardTitle>
                  <CardDescription>{ward.building || "Building not set"} · Floor {ward.floor} · {ward.department}</CardDescription>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant="navy">{ward.ward_type.replace(/_/g, " ")}</Badge>
                  {!ward.active && <Badge variant="neutral">Inactive</Badge>}
                  {isAdmin && ward.active && (
                    <>
                      <Button type="button" size="sm" variant="secondary" onClick={() => startEditing(ward.id)}>Edit</Button>
                      <Button type="button" size="sm" variant="ghost" disabled={ward.total_beds > 0 || updateWard.isPending} onClick={() => updateWard.mutate({ wardId: ward.id, changes: { active: false } })}>Deactivate</Button>
                    </>
                  )}
                </div>
              </div>
            </CardHeader>
            <CardContent>
              <div className="mb-4 grid grid-cols-2 gap-3 text-center sm:grid-cols-5">
                <div><p className="font-semibold">{ward.total_beds}</p><p className="text-xs text-slate-500">Active beds</p></div>
                <div><p className="font-semibold">{ward.occupied_beds}</p><p className="text-xs text-slate-500">Occupied</p></div>
                <div><p className="font-semibold text-teal-700">{ward.vacant_beds}</p><p className="text-xs text-slate-500">Vacant</p></div>
                <div><p className="font-semibold text-amber-700">{ward.unavailable_beds}</p><p className="text-xs text-slate-500">Unavailable</p></div>
                <div><p className="font-semibold text-emerald-700">{ward.ready_beds}</p><p className="text-xs text-slate-500">Ready</p></div>
              </div>
              <div className="space-y-2">
                {activeBeds.filter((bed) => bed.ward_id === ward.id).map((bed) => {
                  const edit = bedEdits[bed.id] ?? { wardId: bed.ward_id, room: bed.room_number };
                  return (
                    <div key={bed.id} className="flex flex-wrap items-center gap-2 rounded-md border border-slate-200 p-2">
                      <span className="min-w-32 text-sm font-medium">{bed.bed_code}</span>
                      {isAdmin ? (
                        <>
                          <input aria-label={`Room for ${bed.bed_code}`} value={edit.room} onChange={(event) => setBedEdits({ ...bedEdits, [bed.id]: { ...edit, room: event.target.value } })} className="w-28 rounded-md border border-slate-300 px-2 py-1.5 text-sm" />
                          <select aria-label={`Ward for ${bed.bed_code}`} value={edit.wardId} onChange={(event) => setBedEdits({ ...bedEdits, [bed.id]: { ...edit, wardId: event.target.value } })} className="rounded-md border border-slate-300 px-2 py-1.5 text-sm">
                            {activeWards.map((destination) => <option key={destination.id} value={destination.id}>{destination.code}</option>)}
                          </select>
                          <Button type="button" size="sm" variant="secondary" disabled={updateBed.isPending} onClick={() => updateBed.mutate({ bedId: bed.id, changes: { room_number: edit.room, ward_id: edit.wardId } })}>Save</Button>
                          <Button type="button" size="sm" variant="ghost" disabled={deactivateBed.isPending || Boolean(bed.active_case_id)} onClick={() => deactivateBed.mutate(bed.id)}>Deactivate bed</Button>
                        </>
                      ) : (
                        <span className="text-sm text-slate-600">Room {bed.room_number}</span>
                      )}
                    </div>
                  );
                })}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {isAdmin && inactiveBeds.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Inactive Bed History</CardTitle>
            <CardDescription>Inactive beds remain stored for historical workflows and audit records.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {inactiveBeds.map((bed) => (
              <div key={bed.id} className="flex justify-between rounded-md border p-2 text-sm">
                <span>{bed.bed_code} · {bed.ward_name} · Room {bed.room_number}</span>
                <Badge variant="neutral">Inactive</Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
