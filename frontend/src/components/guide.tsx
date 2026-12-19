import { SourceLink } from './source-link'

type Screen = [number,string,string,string,string,string]
const glass = 'Clear glass, water and spoon'
const starch: Screen = [6,'Starch in dairy solids','Small pan, water, dropper and tincture of iodine','Boil 2–3 mL of sample with 5 mL water. Cool completely. Add 2–3 drops of iodine tincture.','Blue suggests starch.','Starch from other ingredients or utensils can also react.']
const fat: Screen = [6,'Starchy fillers','Glass bowl, teaspoon and tincture of iodine','Place half a teaspoon of the fat in the bowl. Add 2–3 drops of iodine tincture.','Blue suggests starch.','This cannot identify the filler or detect substituted oils. Residue on utensils can interfere.']
const grain: Screen = [16,'Added colour',glass,'Put two teaspoons of grains in water. Mix and watch immediately.','Immediate colour release warrants a closer check.','Natural pigments and cloudy starch water can confuse the observation. This cannot identify the rice variety.']
const dal: Screen = [15,'Possible mixing with khesari dal','Clear plate and good lighting','Spread a small handful in a single layer. Look for unusually square pieces with a sloping edge.','Set unusual pieces aside for identification.','Broken grains can have similar edges. Shape cannot establish species.']
const sediment: Screen = [11,'Insoluble material such as chalk',glass+', kitchen scale','Dissolve 10 g in water. Let the glass stand.','Look for sediment after dissolving.','Natural residue or undissolved crystals can look similar. Sediment cannot establish chalk content.']
const screens:Record<number,Screen>={
  1:starch,2:[5,'Possible dilution','Clean polished plate and dropper','Tilt the plate. Place one drop of milk near the top.','Rapid flow without a white trail may suggest dilution.','Slope, temperature and milk composition affect flow.'],
  3:fat,4:[11,'Possible sugar solution',glass,'Leave the water still. Add one drop of honey.','Quick dispersal is a weak signal only.','Temperature and consistency affect dispersal. This cannot detect or rule out syrup reliably.'],
  5:[28,'Added colour',glass,'Add one teaspoon of powder to water. Watch as it settles.','Strong yellow colour in the water is a reason to investigate.','Natural pigment varies. This cannot identify a dye or test for lead.'],
  6:[23,'Water-soluble colour',glass,'Sprinkle powder on still water. Watch without stirring.','Immediate descending coloured streaks warrant investigation.','Spice particles can also leave trails. This cannot identify the colourant.'],
  8:grain,13:[8,'Possible oil blending','Clear glass and refrigerator','Pour a little oil into the glass. Refrigerate for 30 minutes without freezing.','Check for a liquid layer above solidified oil.','Uneven cooling can produce layers. This cannot identify a second oil.'],
  15:[28,'Floating fibres',glass,'Sprinkle powder over water. Look at the surface.','Floating fibrous material may merit testing for bran or sawdust.','Natural husk fragments also float.'],
  16:[26,'Dark surface coating','Clean dry hands','Rub a few seeds gently between your palms. Inspect your hands and wash them.','Black transfer may indicate a coating.','Dust can transfer too. This cannot identify charcoal or grass seeds.'],
  17:[21,'Possible seed substitution','White paper and magnifier','Spread whole peppercorns on paper. Compare surfaces and shapes.','Look for smoother oval seeds among wrinkled peppercorns.','Natural differences and damage can mimic another seed.'],
  18:[29,'Dyed threads',glass,'Put a few strands into water. Watch how quickly colour spreads.','Very rapid release may suggest added dye.','Natural colour also diffuses. Temperature and broken threads affect speed.'],
  19:[22,'Earthy material',glass,'Shake a small portion with water in a closed glass jar. Leave to settle.','Inspect any sediment.','Declared ingredients in compounded hing can settle too. This cannot identify soapstone.'],
  20:[15,'Bran content',glass,'Sprinkle one spoon of flour over water. Inspect floating particles.','Visible bran can be compared with the flour description.','Whole wheat naturally contains bran. Floating bran alone cannot show excess.'],
  21:grain,22:dal,23:dal,24:dal,25:dal,26:dal,27:sediment,28:sediment,
  29:[25,'Insoluble impurities',glass,'Stir a spoonful of salt into water. Wait for it to dissolve.','Check for whitish clouding and settled matter.','Other solids can cause clouding. This does not measure iodine.'],
  31:fat,32:starch,
  37:[35,'Added colour in loose tea','Filter paper, water and dropper','Place loose tea on the paper. Add water drop by drop.','Look for distinct coloured streaks spreading across the paper.','Natural tea colour can stain paper. A streak cannot identify a dye.'],
  38:[34,'Sediment in ground coffee',glass,'Add half a teaspoon to water. Stir for one minute. Wait five minutes.','Inspect the bottom for sediment.','Coffee grounds can settle too. Sediment cannot confirm clay.'],
}
const buying = [
  'milk type and paneer variant','milk class and fat declaration','ghee identity and listed fats','added ingredients and origin',
  'powder versus whole turmeric','colour declarations and spice blends','mustard oil versus a blend','rice variety and blend wording',
  'gram flour versus a flour mix','juice percentage and drink description','sunflower oil and blend declaration','groundnut oil identity and allergen wording',
  'coconut oil processing description','sesame oil and other listed oils','ground coriander versus masala','whole seeds and visible debris',
  'whole pepper versus ground spice','threads versus a coloured mixture','pure versus compounded hing','whole wheat versus mixed flour',
  'rice variety and broken grains','toor grain shape and mixed pulses','split Bengal gram identity','whole versus split moong',
  'hulled versus whole black gram','whole versus split masoor','sugar type and visible grit','jaggery form and visible residue',
  'iodisation declaration','plain versus sweetened curd and storage directions','salted versus unsalted butter','milk solids and added ingredients',
  'flour types and allergen statement','listed fats and added sugars','seasoning sachet ingredients and serving size','frying oil and seasoning ingredients',
  'loose leaves versus flavoured tea','coffee and chicory proportions','cap seal and bottling details','shell cracks and packing date',
]
export function Guide({code,name,category}:{code:string;name:string;category?:string|null}){
  const id=Number(code.slice(4))
  const test=screens[id]
  return <section className="paper guide"><small>{category}</small><h2>Home-Based Testing Guide · {name}</h2>
    <p>Before buying, check {buying[id-1] || 'the label and batch details'}.</p>
    {test ? <details><summary>{test[1]} · Preliminary screen</summary>
      <p><strong>Materials</strong> · {test[2]}</p>
      <p>Use a separate sample. Discard it after testing. Never taste it.</p>
      {test[0]===6 && <p>Adults only. Keep iodine away from children, eyes and flames. Never heat iodine.</p>}
      <ol className="list-decimal pl-6">{test[3].split('. ').map(step=><li key={step}>{step}</li>)}</ol>
      <p><strong>Observation</strong> · {test[4]} {test[5]}</p>
      <p>No visible signal only means this screen found none. Neither outcome establishes purity or safety. Seek laboratory confirmation.</p>
      <SourceLink className="text-link" href={'https://fssai.gov.in/docs/knowledge-hub/books/DART-Book.pdf#page='+test[0]}>FSSAI DART · PDF page {test[0]}</SourceLink>
    </details> : <p>No household screen for this product has been verified here. Keep the pack, receipt and batch details for a laboratory enquiry. Appearance alone cannot establish adulteration.</p>}
  </section>
}
