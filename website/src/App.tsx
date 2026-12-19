import Nav from './components/Nav'
import Hero from './components/Hero'
import Loop from './components/Loop'
import Phases from './components/Phases'
import Editions from './components/Editions'
import Download from './components/Download'
import GetStarted from './components/GetStarted'
import Footer from './components/Footer'

export default function App() {
  return (
    <>
      <Nav />
      <main id="top">
        <Hero />
        <div className="divider" />
        <Loop />
        <div className="divider" />
        <Phases />
        <div className="divider" />
        <Editions />
        <div className="divider" />
        <Download />
        <div className="divider" />
        <GetStarted />
        <Footer />
      </main>
    </>
  )
}
