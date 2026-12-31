"""Small helper to write Blueprint graphs from Python: nodes by name, wires by pin name. Used by drive_car.py and collapse_blueprint.py."""
import unreal

EAL, BT = unreal.EditorAssetLibrary, unreal.BlueprintToolset
KM, PC, KS, GS = "KismetMathLibrary.", "PlayerController.", "KismetSystemLibrary.", "GameplayStatics."
MPC = "/Game/City/Player/MPC_City.MPC_City"


class Kit:
    """Opens or makes a Blueprint and empties its event graph."""
    def __init__(self, folder, name, parent):
        p = folder + "/" + name
        self.old = EAL.does_asset_exist(p)
        self.bp = unreal.load_asset(p) if self.old else BT.create(folder, name, parent)
        self.sds, self.B = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem), unreal.SubobjectDataBlueprintFunctionLibrary
        self.made, self.x, self.last, self.wires = {}, 0, None, []

    def handles(self):
        return {str(self.B.get_variable_name(self.B.get_data(h))): h for h in self.sds.k2_gather_subobject_data_for_blueprint(self.bp)}

    def part(self, name, cls, under=None, **kw):
        """Add (or find) a component and set its values."""
        hs = self.handles()
        h = hs.get(name)
        if not h:
            par = unreal.AddNewSubobjectParams()
            par.set_editor_property("parent_handle", hs[under] if under else self.sds.k2_gather_subobject_data_for_blueprint(self.bp)[0])
            par.set_editor_property("new_class", cls)
            par.set_editor_property("blueprint_context", self.bp)
            h, why = self.sds.add_new_subobject(par)
            self.sds.rename_subobject(h, unreal.Text(name))
        c = self.B.get_object(self.B.get_data(h))
        for k, v in kw.items():
            c.set_editor_property(k, v)
        return c

    def vars(self, **kinds):
        have = [str(v) for v in unreal.BlueprintEditorLibrary.list_member_variable_names(self.bp)]
        for n, k in kinds.items():
            if n not in have:
                BT.add_variable(self.bp, n, k)
            unreal.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(self.bp, n, True)

    def ref(self, name, cls):
        """A variable that points at an object."""
        if name not in [str(v) for v in unreal.BlueprintEditorLibrary.list_member_variable_names(self.bp)]:
            BT.add_object_variable(self.bp, name, cls)

    def begin(self):
        BT.compile_blueprint(self.bp)
        self.g = BT.get_graph(self.bp, "EventGraph")
        for n in BT.find_nodes(self.g, "") if self.old else []:
            BT.delete_node(n)

    def event(self, name="ReceiveTick", key="tick"):
        self.made[key] = BT.add_event(self.bp, name, unreal.IntPoint(0, 0 if key == "tick" else -600))
        self.last = (key, "then")

    def node(self, key, ref):
        self.x += 1
        self.made[key] = BT.create_node(self.g, "|IfThenElse" if ref == "Branch" else ref, unreal.IntPoint(260 * (self.x % 14), 180 * (self.x // 14) + 200))
        return key

    def search(self, key, *queries):
        """Make a node that has no plain name (self, casts) by searching the editor's list for it."""
        seen = []
        for q in queries:
            for m in list(BT.find_references_for_palette_entry(self.g, q)) + list(BT.find_node_references(self.g, q, None)):
                ref = str(m.get_editor_property("reference"))
                seen.append(ref)
                if ref.split("|")[-1].lower().replace(" ", "") in [v.split("|")[-1].lower().replace(" ", "") for v in queries]:
                    return self.node(key, ref)
        raise RuntimeError("no node for %s among %s" % (queries, seen[:12]))

    def pin(self, key, name, out):
        i = BT.get_node_infos([self.made[key]])[0]
        ps = i.output_pins if out else i.input_pins
        for p in ps:
            if str(p.name).lower().replace(" ", "") in (name.lower(), "b" + name.lower()):
                return p.pin_id
        raise RuntimeError("%s has pins %s, not %s" % (key, [str(p.name) for p in ps], name))

    def wire(self, a, b, bn, an="ReturnValue"):
        if isinstance(a, tuple):
            a, an = a
        BT.connect_pins(self.pin(a, an, True), self.pin(b, bn, False))
        self.wires.append((b, bn))

    def let(self, key, /, **v):
        for n, q in v.items():
            BT.set_pin_value(self.pin(key, n, False), str(q))

    def put(self, key, /, **v):
        """Each input: a node key, a (node, pin) pair, or a plain value given as a number or '=text'."""
        for n, q in v.items():
            if isinstance(q, tuple) or (isinstance(q, str) and not q.startswith("=")):
                self.wire(q, key, n)
            else:
                self.let(key, **{n: q[1:] if isinstance(q, str) else q})
        return key

    def fn(self, key, ref, /, **v):
        """A value node."""
        self.node(key, ref)
        return self.put(key, **v)

    def math(self, key, op, a, b):
        return self.fn(key, KM + op + "_DoubleDouble", A=a, B=b)

    def get(self, name):
        """Read a variable or component of this Blueprint: a (node, pin) pair."""
        k = "get%s%d" % (name, self.x)
        self.node(k, "self." + name)
        return k, name

    def do(self, key, ref, /, **v):
        """The next action in the chain."""
        self.node(key, ref)
        BT.connect_pins(self.pin(self.last[0], self.last[1], True), self.pin(key, "execute", False))
        self.last = (key, "then")
        return self.put(key, **v)

    def set(self, name, value):
        k = "set%s%d" % (name, self.x)
        return self.do(k, "set self." + name, **{name: value})

    def branch(self, key, cond):
        """Goes on under 'then'; continue the other side with self.last = (key, 'else')."""
        return self.do(key, "Branch", Condition=cond)

    def shared(self, key, name):
        return self.do(key, "KismetMaterialLibrary.GetScalarParameterValue", Collection="=" + MPC, ParameterName="=" + name)

    def share(self, key, name, value):
        return self.do(key, "KismetMaterialLibrary.SetScalarParameterValue", Collection="=" + MPC, ParameterName="=" + name, ParameterValue=value)

    def done(self):
        # Unreal drops wires without a word when a later one changes the type of a node, so look again at every one
        lost = []
        for key, name in self.wires:
            for p in BT.get_node_infos([self.made[key]])[0].input_pins:
                if str(p.name).lower().replace(" ", "") in (name.lower(), "b" + name.lower()) and not len(p.connected_pins):
                    lost.append(key + "." + name)
        if lost:
            raise RuntimeError("%s lost wires: %s" % (self.bp.get_name(), lost))
        said = [str(q) for q in BT.compile_blueprint(self.bp)]
        if said:
            raise RuntimeError("%s: %s" % (self.bp.get_name(), said))
        EAL.save_loaded_asset(self.bp)
        return self.bp.generated_class()
