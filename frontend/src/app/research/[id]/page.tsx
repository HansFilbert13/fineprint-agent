import Workspace from '@/components/Workspace'

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params
  return <Workspace key={id} id={id} />
}
