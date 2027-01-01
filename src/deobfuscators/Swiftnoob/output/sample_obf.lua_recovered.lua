local folder = Instance.new("Folder")
folder.Name = "PartStorm"
folder.Parent = workspace
local materials = {Enum.Material.Neon, Enum.Material.Plastic, Enum.Material.Metal, Enum.Material.Glass, Enum.Material.ForceField}
for i = 1, 20, 1 do
    local part = Instance.new("Part")
    part.Name = ("StormPart_" .. i)
    part.Size = Vector3.new(math.random(1, 6), math.random(1, 6), math.random(1, 6))
    part.Position = Vector3.new(math.random((-80), 80), math.random(20, 150), math.random((-80), 80))
    part.Color = Color3.fromRGB(math.random(0, 255), math.random(0, 255), math.random(0, 255))
    part.Material = materials[math.random(1, (#materials))]
    part.Anchored = false
    part.CanCollide = true
    part.Parent = folder
end
print("spawned", (#folder:GetChildren()), "parts")
