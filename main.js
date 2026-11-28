console.log('hello')

var globe = new Globe(document.getElementById('globe'))
globe.showGraticules(true)
globe.showAtmosphere(false)
globe.backgroundColor('#aaaaaa')

fetch('./data/50m/countries.json').then(res => {
  if (res.ok) {
    return res.json();
  }
}).then(data => {
  console.log(data)
  globe.polygonsData(data.features)
})

