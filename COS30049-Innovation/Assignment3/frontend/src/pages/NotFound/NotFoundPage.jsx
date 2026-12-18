import Button from '../../components/Button.jsx'
import PageHeader from '../../components/PageHeader.jsx'

export default function NotFoundPage() {
  return <div className="page">
    <PageHeader title="Page not found" description="Check the address, or use the queue to find a saved result."
      actions={<><Button variant="primary" to="/overview">Go to overview</Button><Button to="/queue">Find a saved result</Button></>} />
  </div>
}
