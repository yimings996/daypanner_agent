import ReactDOM from 'react-dom/client'
import Demo from './Demo'
import './index.css'
import samples from './sample.generated.json'

ReactDOM.createRoot(document.getElementById('root')).render(
  <Demo samples={samples} />
)
