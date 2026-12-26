import ReactDOM from 'react-dom/client'
import Demo from './Demo'
import loadDay from './loadDay'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')).render(
  <Demo showcase loadDay={loadDay} />
)
