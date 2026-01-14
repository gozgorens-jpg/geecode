
var vv = ee.Image("projects/inspired-bus-478401-r1/assets/vvafterandbeforergb")
Map.addLayer(vv, {}, '^VV')
var vh = ee.Image("projects/inspired-bus-478401-r1/assets/vhafterandbeforergb")
Map.addLayer(vh, {}, '^VV')
var stack = ee.Image("projects/inspired-bus-478401-r1/assets/pcastack")
Map.addLayer(stack, {}, 'stack')

var polygons = flood.merge(nonflood)
var sample = polygons.randomColumn()

var trainingsample = sample.filter('random <= 0.8')
var validationsample = sample.filter('random > 0.8')

var training = stack.sampleRegions({
  collection : trainingsample,
  properties: ['Class'],
  scale: 10,
  
})

var validation = stack.sampleRegions({
  collection : validationsample,
  properties: ['Class'],
  scale: 10,
  
})


var RFClassifier = ee.Classifier.smileRandomForest(150).train(training, 'Class')

var Classified = stack.classify(RFClassifier)

var Palette= [
  'yellow',
  'blue',
  'red',
  'purple'
  ]
Map.addLayer(Classified, {palette: Palette, min: 1, max: 5}, 'Flood Map')

//// Accuracy Assessment

// Get a confusion matrix and overall accuracy for the training sample.

var trainAccuracy = RFClassifier.confusionMatrix();

print('Training error matrix', trainAccuracy);

print('Training overall accuracy', trainAccuracy.accuracy());



// Get a confusion matrix and overall accuracy for the validation sample.

validation = validation.classify(RFClassifier);

var validationAccuracy = validation.errorMatrix('Class', 'classification');

print('Validation error matrix', validationAccuracy);

print('Validation accuracy', validationAccuracy.accuracy());





///// Variable Importance

var explain = RFClassifier.explain();

print(explain, 'Explain');



//Variable Importance of RF Classifier

var variable_importance = ee.Feature(null, ee.Dictionary(explain).get('importance'));



// Chart of Variable Importance of RF Classifier

var chartTitle = 'Random Forest: Bands Variable Importance';

var chart =

    ui.Chart.feature.byProperty(variable_importance)

      .setChartType('BarChart')

      .setOptions({

        title: chartTitle,

        legend: {position: 'none'},

        hAxis: {title: 'Importance'},

        vAxis: {title: 'Bands'}

      });

// Chart: Location and Plot

chart.style().set({

  position: 'bottom-left',

  width: '400px',

  height: '400px'

});

Map.add(chart);





////// Export

Export.image.toDrive({

  image: Classified,

  description: 'RF_Classified_map',


  scale: 20,

  fileFormat: 'GeoTIFF',

  maxPixels: 1e9,

});





var geometry= ee.FeatureCollection('projects/inspired-bus-478401-r1/assets/benimgibi')

// === İKİNCİL REFERANS TÜRETME ===

// ADIM 1: Sentinel-2 optik görüntü al
var s2_collection = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') // Surface Reflectance
  .filterDate('2025-10-22', '2025-10-30') // SEL TARİHİ - değiştirin
  .filterBounds(geometry)
  .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 30)) // Az bulutlu
  .median() // Birden fazla görüntünün ortalaması

// ADIM 2: NDWI hesapla (Normalized Difference Water Index)
// NDWI = (Green - NIR) / (Green + NIR)
// Yeşil su yansıtır, NIR su absorbe eder → su pozitif, kara negatif
var ndwi = s2_collection.normalizedDifference(['B3', 'B8']) // B3=Green, B8=NIR

// ADIM 3: Eşik değerle su tespiti
var current_water = ndwi.gt(0.2) // 0.2'den büyük = su
// Eşik değerleri: -1 to +1 arası
// > 0.3 = kesinlikle su
// 0.0 - 0.3 = muhtemelen su
// < 0.0 = kara

// ADIM 4: JRC Kalıcı Su Verisi (30 yıllık ortalam)
var gsw = ee.Image('JRC/GSW1_4/GlobalSurfaceWater')
var occurrence = gsw.select('occurrence') // 0-100 arası (% kaç zaman su)
var permanent_water = occurrence.gt(30) // %30'dan fazla → göl, nehir, deniz

// ADIM 5: Sel suyu = Şu anki su - Kalıcı su
var flood_water_reference = current_water.and(permanent_water.not())
// and() = her ikisi de doğru
// not() = değilini al

// ADIM 6: Görselleştir
Map.addLayer(ndwi, {min: -1, max: 1, palette: ['red', 'yellow', 'white', 'cyan', 'blue']}, 
             'NDWI')
Map.addLayer(current_water, {palette: 'blue'}, 'Current Water (NDWI)')
Map.addLayer(permanent_water, {palette: 'darkblue'}, 'Permanent Water (JRC)')
Map.addLayer(flood_water_reference, {palette: 'red'}, 'Flood Water (Reference)')

// ADIM 7: Sizin sınıflandırmanızla karşılaştır
var yourFlood = Classified.eq(1) // Sizin SAR tabanlı sel haritanız

// Karşılaştırma
var agreement = yourFlood.eq(flood_water_reference) // Eşit mi?
var true_positive = yourFlood.and(flood_water_reference) // Her ikisi de sel
var false_positive = yourFlood.and(flood_water_reference.not()) // Siz sel dediniz, referans hayır
var false_negative = yourFlood.not().and(flood_water_reference) // Siz hayır dediniz, referans sel

Map.addLayer(true_positive, {palette: 'green'}, 'DOĞRU: Her ikisi de sel')
Map.addLayer(false_positive, {palette: 'yellow'}, 'YANLIŞ: Siz sel dediniz ama değilmiş')
Map.addLayer(false_negative, {palette: 'orange'}, 'KAÇAN: Sel varmış ama siz bulamadınız')

// ADIM 8: İstatistikler
var stats = ee.Dictionary({
  'Your flood pixels': yourFlood.reduceRegion({
    reducer: ee.Reducer.sum(), 
    geometry: geometry, 
    scale: 30, 
    maxPixels: 1e9
  }),
  'Reference flood pixels': flood_water_reference.reduceRegion({
    reducer: ee.Reducer.sum(), 
    geometry: geometry, 
    scale: 30, 
    maxPixels: 1e9
  }),
  'Agreement pixels': true_positive.reduceRegion({
    reducer: ee.Reducer.sum(), 
    geometry: geometry, 
    scale: 30, 
    maxPixels: 1e9
  })
})

print('📊 NDWI+JRC Validation Stats:', stats)



